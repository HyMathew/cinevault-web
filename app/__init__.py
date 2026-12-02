import gzip
import hashlib
import hmac
import os
import secrets
from base64 import b64encode
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from flask import Flask, abort, g, request, send_file, session

from .api_client import APIClient, APIError
from .forms import SUPPORTS
from .telemetry import install_request_telemetry

_POSTER_TRANSITION_ENDPOINTS = {"pages.catalogue", "pages.detail"}
_POSTER_TRANSITION_OPT_IN = (
    "@media (prefers-reduced-motion: no-preference){@view-transition{navigation:auto}}"
)
_POSTER_TRANSITION_STYLE_HASH = b64encode(
    hashlib.sha256(_POSTER_TRANSITION_OPT_IN.encode("ascii")).digest()
).decode("ascii")

_COMPRESSIBLE = frozenset(
    {
        "style.css",
        "masterclass.css",
        "overdrive.css",
        "overdrive-management.css",
        "cinema-fonts/fonts.css",
        "quick-search.js",
        "directors-cut.css",
        "final-discovery.css",
        "member-discover.css",
        "directors-spotlight.js",
        "directors-transition.css",
        "directors-transition.js",
        "directors-collector.css",
        "directors-operations.css",
        "directors-operations.js",
        "edition-inspector.css",
        "edition-inspector.js",
        "edition-motion.js",
        "vendor/edition-gsap-3.15.1.min.js",
        "atlas-chronology.js",
        "atlas-chronology.css",
        "vendor/atlas-d3-7.9.2.min.js",
    }
)


@lru_cache(maxsize=len(_COMPRESSIBLE))
def _gzip_asset(path, modified_ns):
    body = gzip.compress(path.read_bytes(), mtime=0)
    return body, hashlib.sha256(body).hexdigest()


class _WebApplication(Flask):
    def send_static_file(self, filename):
        if filename not in _COMPRESSIBLE:
            return super().send_static_file(filename)
        encoding = request.accept_encodings.best_match(("gzip", "identity"))
        if encoding == "gzip" and "Range" not in request.headers:
            path = Path(self.static_folder, filename)
            try:
                modified = path.stat()
                payload, etag = _gzip_asset(path, modified.st_mtime_ns)
            except FileNotFoundError:
                abort(404)
            response = send_file(
                BytesIO(payload),
                download_name=path.name,
                etag=etag,
                last_modified=modified.st_mtime,
                max_age=self.get_send_file_max_age(filename),
            )
            response.headers["Content-Encoding"] = "gzip"
        else:
            response = super().send_static_file(filename)
        response.vary.add("Accept-Encoding")
        return response

    def log_exception(self, exc_info):
        # Flask logs the concrete path and exception text by default.
        self.logger.error("Erreur interne pour la requête %s", g.get("cinevault_request_id", "-"))


def create_app(config=None):
    app = _WebApplication(__name__)
    install_request_telemetry(app)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        API_URL=os.environ.get("API_URL", "http://cinevault-api:8000"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "").lower() == "true",
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if config:
        app.config.update(config)
    app.config.setdefault(
        "ENTERPRISE_ENABLED", os.environ.get("ENTERPRISE_ENABLED", "").lower() == "true"
    )
    app.config.setdefault("CINEVAULT_DEMO_MEDIA", os.environ.get("CINEVAULT_DEMO_MEDIA"))
    secret_file = app.config.get("SECRET_KEY_FILE") or os.environ.get("SECRET_KEY_FILE")
    if secret_file:
        app.config["SECRET_KEY"] = Path(secret_file).read_bytes()
    fallbacks = app.config.get("SECRET_KEY_FALLBACKS")
    if fallbacks is not None and not isinstance(fallbacks, (list, tuple)):
        raise RuntimeError("Les anciennes clés de session doivent former une liste ou un tuple.")
    for key in [app.config["SECRET_KEY"], *(fallbacks or ())]:
        try:
            encoded_key = key.encode("utf-8") if isinstance(key, str) else key
        except UnicodeEncodeError:
            encoded_key = None
        if not isinstance(encoded_key, bytes) or len(encoded_key) < 32:
            raise RuntimeError("La clé de session doit contenir au moins 32 octets UTF-8 ou bruts.")
    client_key = app.config.get("CLIENT_CONTEXT_KEY")
    client_key_file = app.config.get("CLIENT_CONTEXT_KEY_FILE") or os.environ.get(
        "CLIENT_CONTEXT_KEY_FILE"
    )
    if client_key is None and client_key_file:
        client_key = Path(client_key_file).read_bytes()
    if client_key is not None and (not isinstance(client_key, bytes) or len(client_key) < 32):
        raise RuntimeError("La clé de contexte client doit contenir au moins 32 octets.")
    app.extensions["cinevault_api"] = app.config.get("API_CLIENT") or APIClient(
        app.config["API_URL"],
        enterprise=app.config["ENTERPRISE_ENABLED"] is True,
        client_context_key=client_key,
    )

    @app.context_processor
    def context():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        manager = not app.config["ENTERPRISE_ENABLED"] or bool(
            g.get("user") and g.user["role"] in ("manager", "admin")
        )
        return {
            "csrf_token": session["csrf_token"],
            "supports": SUPPORTS,
            "can_manage": manager,
            "poster_transition_opt_in": _POSTER_TRANSITION_OPT_IN,
        }

    @app.before_request
    def verify_csrf():
        if request.endpoint == "transfer.catalogue":
            request.max_content_length = 2 * 1024 * 1024
        elif request.endpoint == "pages.film_form":
            # URL encoding plus reversible list originals can exceed 64 KiB.
            request.max_content_length = 256 * 1024
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            expected = session.get("csrf_token", "")
            received = request.form.get("csrf_token", "")
            if (
                not expected
                or not received.isascii()
                or not hmac.compare_digest(expected, received)
            ):
                abort(400, description="Formulaire expiré ou jeton de sécurité invalide.")

    from .routes import pages

    app.register_blueprint(pages)
    app.add_template_global(lambda film: None, name="demo_media_for")
    if app.config["ENTERPRISE_ENABLED"] is True:
        if manifest := app.config["CINEVAULT_DEMO_MEDIA"]:
            from .demo_media import install_demo_media

            install_demo_media(app, manifest)
        from .accounts import install_accounts

        install_accounts(app)
        from .personal import bp as personal_bp

        app.register_blueprint(personal_bp)
        from .lending import bp as lending_bp

        app.register_blueprint(lending_bp)
        from .transfer import bp as transfer_bp

        app.register_blueprint(transfer_bp)
        from .insights import bp as insights_bp

        app.register_blueprint(insights_bp)
        from .metadata_views import bp as metadata_bp

        app.register_blueprint(metadata_bp)
        from .scan import bp as scan_bp

        app.register_blueprint(scan_bp)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' https://upload.wikimedia.org https://thumb.wikimedia.org; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        if app.config["ENTERPRISE_ENABLED"] and request.endpoint in _POSTER_TRANSITION_ENDPOINTS:
            response.headers["Content-Security-Policy"] += (
                f"; style-src 'self' 'sha256-{_POSTER_TRANSITION_STYLE_HASH}'"
            )
        return response

    @app.errorhandler(APIError)
    def api_error(error):
        from flask import render_template

        app.logger.warning("Erreur du service de données : statut %s", error.status)
        status = error.status if error.status in (401, 403, 404, 409, 412, 422, 428, 429) else 503
        title, message = {
            401: ("Connexion requise", "Votre session a expiré. Connectez-vous à nouveau."),
            403: ("Accès interdit", "Votre rôle ne permet pas cette action."),
            404: (
                "Élément introuvable",
                "L’élément demandé est introuvable ou n’est pas accessible.",
            ),
            409: ("Opération impossible", "Des données liées empêchent cette opération."),
            412: (
                "Données modifiées",
                "Rechargez la ressource et vérifiez les changements avant de réessayer.",
            ),
            422: ("Données invalides", "Vérifiez les champs ou les filtres utilisés."),
            428: ("Version requise", "Rechargez le formulaire avant de réessayer."),
            429: ("Trop de tentatives", "Réessayez dans quelques minutes."),
            503: (
                "Service indisponible",
                "Le service de données est indisponible. Avant de répéter une modification, vérifiez son résultat lorsque le service revient.",
            ),
        }[status]
        headers = {"Retry-After": str(error.retry_after)} if error.retry_after is not None else {}
        return render_template("error.html", title=title, message=message), status, headers

    @app.errorhandler(404)
    def not_found(error):
        from flask import render_template

        return render_template(
            "error.html", title="Page introuvable", message="Cette page ou ce film est introuvable."
        ), 404

    @app.errorhandler(403)
    @app.errorhandler(422)
    def request_error(error):
        from flask import render_template

        title, message = {
            403: ("Accès interdit", "Votre rôle ne permet pas cette action."),
            422: ("Données invalides", "Vérifiez les champs ou les filtres utilisés."),
        }[error.code]
        return render_template("error.html", title=title, message=message), error.code

    return app
