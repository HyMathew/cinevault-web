"""Client HTTP du service de données ; aucune mutation n'est rejouée."""

import hashlib
import hmac
import ipaddress
import json
import time
from urllib.parse import quote, urlsplit

import requests
from flask import has_request_context, request

from .forms import SUPPORTS
from .response_contracts import (
    _text,
    allows_no_content,
    public_dossier,
    related_movies,
    valid_response,
)
from .telemetry import record_api_request_id


def safe_poster(value):
    if not isinstance(value, dict) or any(
        not _text(value.get(k))
        for k in ("image_url", "source_url", "license_url", "artist", "license")
    ):
        return None
    try:
        image, source, license = (
            urlsplit(value[k]) for k in ("image_url", "source_url", "license_url")
        )
    except ValueError:
        return None
    if any(url.scheme != "https" or url.query or url.fragment for url in (image, source, license)):
        return None
    if image.netloc not in (
        "upload.wikimedia.org",
        "thumb.wikimedia.org",
    ) or not image.path.startswith("/wikipedia/commons/"):
        return None
    if source.netloc != "commons.wikimedia.org" or not source.path.startswith("/wiki/File:"):
        return None
    if (
        license.netloc not in ("creativecommons.org", "commons.wikimedia.org")
        or len(value["artist"]) > 240
    ):
        return None
    return value


class APIError(Exception):
    def __init__(self, status, message, fields=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.fields = fields or {}
        self.retry_after = (
            retry_after if type(retry_after) is int and 1 <= retry_after <= 3600 else None
        )


class APIClient:
    def __init__(self, base_url, enterprise=False, client_context_key=None):
        self.base_url = base_url.rstrip("/")
        self.enterprise = enterprise
        if client_context_key is not None and (
            not isinstance(client_context_key, bytes) or len(client_context_key) < 32
        ):
            raise RuntimeError("La clé de contexte client doit contenir au moins 32 octets.")
        self.client_context_key = client_context_key

    def request(self, method, path, **kwargs):
        timeout = kwargs.pop("timeout", (2, 5))
        if (
            method in ("POST", "PUT")
            and "json" in kwargs
            and any(
                path == root or path.startswith(root + "/")
                for root in ("/api/films", "/api/v1/movies")
            )
        ):
            # ASCII escaping can triple valid Unicode movie bodies past the API limit.
            try:
                kwargs["data"] = json.dumps(
                    kwargs.pop("json"), ensure_ascii=False, allow_nan=False
                ).encode("utf-8")
            except (ValueError, TypeError, UnicodeError) as exc:
                raise APIError(422, "Données de film invalides.") from exc
            kwargs["headers"] = {**kwargs.get("headers", {}), "Content-Type": "application/json"}
        try:
            response = requests.request(
                method, self.base_url + path, timeout=timeout, allow_redirects=False, **kwargs
            )
        except requests.RequestException as exc:
            raise APIError(503, "Le service de données est indisponible.") from exc
        record_api_request_id(getattr(response, "headers", {}).get("X-Request-ID"))
        if 300 <= response.status_code < 400:
            raise APIError(503, "Redirection inattendue du service de données.")
        if response.status_code >= 400:
            try:
                result = response.json()
            except (ValueError, RecursionError) as exc:
                raise APIError(503, "Réponse invalide du service de données.") from exc
            error = result.get("error") if isinstance(result, dict) else None
            if not isinstance(error, dict) or not _text(error.get("message")):
                raise APIError(503, "Réponse invalide du service de données.")
            fields = error.get("fields", {})
            if not isinstance(fields, dict) or any(
                not _text(key) or not _text(value) for key, value in fields.items()
            ):
                raise APIError(503, "Réponse invalide du service de données.")
            try:
                retry_after = (
                    int(getattr(response, "headers", {}).get("Retry-After", ""))
                    if response.status_code in (429, 503)
                    else None
                )
            except (ValueError, TypeError):
                retry_after = None
            raise APIError(
                response.status_code,
                error["message"],
                fields,
                retry_after=retry_after,
            )
        if response.status_code == 204:
            if allows_no_content(method, path):
                return None
            raise APIError(503, "Réponse invalide du service de données.")
        try:
            result = response.json()
        except (ValueError, RecursionError) as exc:
            raise APIError(503, "Réponse invalide du service de données.") from exc
        if not valid_response(method, path, result):
            raise APIError(503, "Réponse invalide du service de données.")
        return result

    def list(self, q="", support=""):
        if self.enterprise:
            return self.search(q=q, support=support)["films"]
        result = self.request("GET", "/api/films", params={"q": q, "support": support})
        try:
            return result["films"]
        except (KeyError, TypeError) as exc:
            raise APIError(503, "Réponse invalide du service de données.") from exc

    def get(self, film_id, *, include_related=False):
        try:
            if self.enterprise:
                dossier = self._public_dossier(film_id) if include_related else None
                if dossier is not None:
                    movie, copies, availability = (
                        dossier,
                        dossier["copies"],
                        dossier["availability"],
                    )
                else:
                    movie = self._public_movie(film_id, include_related=include_related)
                    copies = self.copies(film_id)
                    # The older API exposes separate snapshots. Only the aggregate stock is usable.
                    availability = self.request(
                        "GET", "/api/v1/availability", params={"movie_id": film_id}
                    )
                    availability = {k: v for k, v in availability.items() if k != "free_copy_ids"}
                view = self.movie_view(movie, copies=copies)
                if include_related:
                    view["related"] = related_movies(movie.get("related"), film_id)
                view["availability"] = availability
                if view.get("external_source"):
                    view["poster"] = self.posters([film_id]).get(film_id)
                return view
            return self.request("GET", "/api/films/" + quote(film_id, safe=""))
        except APIError as exc:
            if exc.status == 404:
                return None
            raise

    def _public_dossier(self, film_id):
        path = "/api/v1/movies/" + quote(film_id, safe="")
        try:
            dossier = self.request("GET", path, params={"include": "dossier"})
        except APIError as error:
            if error.status == 422 and error.fields == {"include": "Projection inconnue."}:
                return None
            raise
        if not public_dossier(dossier, film_id):
            raise APIError(503, "Réponse invalide du service de données.")
        return dossier

    def _public_movie(self, film_id, *, include_related=False):
        path = "/api/v1/movies/" + quote(film_id, safe="")
        projection = {"params": {"include": "related"}} if include_related else {}
        return self.request("GET", path, **projection)

    def atlas_pivot(self, film_id):
        return self.movie_view(self._public_movie(film_id))

    def create(self, data, token=""):
        if self.enterprise:
            body = self.movie_payload(data)
            body["initial_copy"] = {
                "support": data["support"],
                "location": "",
                "condition": "unknown",
            }
            movie = self.account_request(
                token,
                "POST",
                "/movies",
                json=body,
                timeout=(2, 25) if body.get("external_id") else (2, 5),
            )
            return self.movie_view(movie)
        return self.request("POST", "/api/films", json=data)

    def update(self, film_id, data, token="", version=""):
        if self.enterprise:
            movie = self.request(
                "PUT",
                "/api/v1/movies/" + quote(film_id, safe=""),
                headers={"Authorization": "Bearer " + token, "If-Match": version},
                json=self.movie_payload(data),
                timeout=(2, 25) if data.get("external_id") else (2, 5),
            )
            return self.movie_view(movie)
        return self.request("PUT", "/api/films/" + quote(film_id, safe=""), json=data)

    def delete(self, film_id, token="", version=""):
        if self.enterprise:
            return self.request(
                "DELETE",
                "/api/v1/movies/" + quote(film_id, safe=""),
                headers={"Authorization": "Bearer " + token, "If-Match": version},
            )
        return self.request("DELETE", "/api/films/" + quote(film_id, safe=""))

    @staticmethod
    def movie_view(movie, copies=None, summary=None):
        summary = summary or {
            "count": len(copies or []),
            "supports": list(dict.fromkeys(c["support"] for c in copies or [])),
        }
        return {
            "id": movie["id"],
            "titre": movie["title"],
            "annee": movie["year"],
            "realisateur": movie["director"],
            "acteurs": movie["actors"],
            "synopsis": movie["synopsis"],
            "genres": movie["genres"],
            "_etag": movie["_etag"],
            "support": summary["supports"][0] if summary["supports"] else "autre",
            "copy_count": summary["count"],
            "copy_supports": summary["supports"],
            "copies": copies or [],
            "editions": movie.get("editions", []),
        } | ({"external_source": movie["external_source"]} if "external_source" in movie else {})

    @staticmethod
    def movie_payload(data):
        result = {
            "title": data["titre"],
            "year": data["annee"],
            "director": data["realisateur"],
            "actors": data["acteurs"],
            "synopsis": data["synopsis"],
            "genres": data.get("genres", []),
        }
        if "external_id" in data:
            result["external_id"] = data["external_id"]
        if "editions" in data:
            result["editions"] = data["editions"]
        return result

    def search(
        self,
        include_posters=False,
        *,
        include_availability=False,
        include_availability_by_support=False,
        **query,
    ):
        params = {key: value for key, value in query.items() if value != ""}
        projection = None
        if include_availability_by_support is True:
            projection = "availability-by-support"
        elif include_availability:
            projection = "availability"
        if projection:
            try:
                result = self.request(
                    "GET", "/api/v1/movies", params={**params, "include": projection}
                )
            except APIError as exc:
                legacy = exc.fields == {"query": "Paramètres invalides."}
                unknown_projection = include_availability_by_support and exc.fields == {
                    "include": "Projection inconnue."
                }
                if exc.status != 422 or not (legacy or unknown_projection):
                    raise
                result = self.request("GET", "/api/v1/movies", params=params)
        else:
            result = self.request("GET", "/api/v1/movies", params=params)
        films = [
            self.movie_view(m, summary=result["copy_summaries"][m["id"]]) for m in result["movies"]
        ]
        availability = result.get("availability")
        per_support = result.get("availability_by_support")
        for film in films:
            if projection and isinstance(availability, dict):
                count = availability.get(film["id"])
                if type(count) is int and 0 <= count <= film["copy_count"]:
                    film["available_count"] = count
            if include_availability_by_support and isinstance(per_support, dict):
                counts = per_support.get(film["id"])
                limit = film.get("available_count")
                if (
                    limit is not None
                    and isinstance(counts, dict)
                    and counts.keys() == SUPPORTS.keys()
                    and all(
                        type(count) is int
                        and 0 <= count <= limit
                        and (not count or support in film["copy_supports"])
                        for support, count in counts.items()
                    )
                ):
                    film["availability_by_support"] = counts
        if include_posters:
            posters = self.posters([film["id"] for film in films if film.get("external_source")])
            for film in films:
                film["poster"] = posters.get(film["id"])
        return {
            "films": films,
            "total": result["total"],
            "limit": result["limit"],
            "offset": result["offset"],
        }

    def posters(self, identities):
        if not identities:
            return {}
        try:
            result = self.request(
                "GET", "/api/v1/posters", params=[("movie_id", identity) for identity in identities]
            )
            values = result.get("posters", {}) if isinstance(result, dict) else {}
            return (
                {
                    key: poster
                    for key, value in values.items()
                    if key in identities and (poster := safe_poster(value)) is not None
                }
                if isinstance(values, dict)
                else {}
            )
        except APIError:
            return {}

    def metadata_search(self, token, query):
        return self.account_request(
            token, "GET", "/metadata/search", params={"q": query}, timeout=(2, 25)
        )

    def metadata_detail(self, token, identity):
        return self.account_request(
            token, "GET", "/metadata/" + quote(identity, safe=""), timeout=(2, 25)
        )

    def copies(self, movie_id):
        return self.request("GET", "/api/v1/copies", params={"movie_id": movie_id})["copies"]

    def copy(self, copy_id):
        return self.request("GET", "/api/v1/copies/" + quote(copy_id, safe=""))

    def inventory_work(self, token, film_id):
        try:
            data = self.account_request(
                token, "GET", "/inventory/movies/" + quote(film_id, safe="")
            )
        except APIError as error:
            if error.status == 404:
                return None
            raise
        if data["movie"]["id"] != film_id:
            raise APIError(503, "Réponse invalide du service de données.")
        film = self.movie_view(data["movie"], copies=data["copies"])
        film["availability"] = data["stock"]
        if film.get("external_source"):
            film["poster"] = self.posters([film_id]).get(film_id)
        return film

    def inventory_lookup(self, token, code, *, after=None):
        params = {"code": code}
        if after is not None:
            params["after"] = after
        return self.account_request(token, "GET", "/inventory/lookup", params=params)

    def create_copy(self, token, data, operation_key=None):
        headers = {"Authorization": "Bearer " + token}
        if operation_key is not None:
            headers["Idempotency-Key"] = operation_key
        return self.request("POST", "/api/v1/copies", headers=headers, json=data)

    def update_copy(self, token, copy_id, data, version):
        return self.request(
            "PUT",
            "/api/v1/copies/" + quote(copy_id, safe=""),
            headers={"Authorization": "Bearer " + token, "If-Match": version},
            json=data,
        )

    def delete_copy(self, token, copy_id, version):
        return self.request(
            "DELETE",
            "/api/v1/copies/" + quote(copy_id, safe=""),
            headers={"Authorization": "Bearer " + token, "If-Match": version},
        )

    def anonymous_auth(self, path, data):
        if self.client_context_key is None:
            return self.request("POST", path, json=data)
        if not has_request_context():
            raise APIError(503, "Contexte de connexion indisponible.")
        try:
            observed = request.remote_addr
            if not observed or "%" in observed:
                raise ValueError()
            address = str(ipaddress.ip_address(observed))
        except ValueError:
            raise APIError(503, "Contexte de connexion indisponible.") from None
        try:
            encoded = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (ValueError, TypeError, UnicodeError):
            raise APIError(422, "Données de connexion invalides.") from None
        timestamp = str(int(time.time()))
        message = "\n".join(
            (
                "cinevault-client-v1",
                timestamp,
                address,
                "POST",
                path,
                hashlib.sha256(encoded).hexdigest(),
            )
        )
        signature = hmac.new(
            self.client_context_key, message.encode("ascii"), hashlib.sha256
        ).hexdigest()
        return self.request(
            "POST",
            path,
            data=encoded,
            headers={
                "Content-Type": "application/json",
                "X-CineVault-Client-IP": address,
                "X-CineVault-Client-Time": timestamp,
                "X-CineVault-Client-Signature": signature,
            },
        )

    def register(self, data):
        return self.anonymous_auth("/api/v1/auth/register", data)

    def login(self, data):
        return self.anonymous_auth("/api/v1/auth/login", data)

    def account_request(self, token, method, path, **kwargs):
        return self.request(
            method, "/api/v1" + path, headers={"Authorization": "Bearer " + token}, **kwargs
        )

    def me(self, token):
        profile = self.account_request(token, "GET", "/me")
        if (
            not isinstance(profile, dict)
            or set(profile) != {"id", "username", "display_name", "role", "enabled"}
            or any(
                not isinstance(profile[k], str) for k in ("id", "username", "display_name", "role")
            )
            or profile["role"] not in ("member", "manager", "admin")
            or profile["enabled"] is not True
        ):
            raise APIError(503, "Profil invalide du service de données.")
        return profile

    def logout(self, token):
        return self.account_request(token, "POST", "/auth/logout")

    def update_profile(self, token, data):
        return self.account_request(token, "PATCH", "/me", json=data)

    def change_password(self, token, data):
        return self.account_request(token, "PUT", "/me/password", json=data)

    def users(self, token, offset=0, **filters):
        return self.account_request(
            token, "GET", "/users", params={"limit": 50, "offset": offset, **filters}
        )

    def update_user(self, token, user_id, data):
        return self.account_request(token, "PATCH", "/users/" + quote(user_id, safe=""), json=data)

    def collections(self, token, **query):
        return self.account_request(
            token, "GET", "/collections", params={k: v for k, v in query.items() if v != ""}
        )

    def collection_shelves(self, token, **query):
        return self.account_request(token, "GET", "/collections/shelves", params=query)

    def declare_collection_shelf(self, token, name):
        return self.account_request(token, "POST", "/collections/shelves", json={"name": name})

    def collection_entry(self, token, entry_id):
        return self.account_request(token, "GET", "/collections/" + quote(entry_id, safe=""))

    def create_entry(self, token, data):
        return self.account_request(token, "POST", "/collections", json=data)

    def update_entry(self, token, entry_id, data, version):
        return self.request(
            "PUT",
            "/api/v1/collections/" + quote(entry_id, safe=""),
            headers={"Authorization": "Bearer " + token, "If-Match": version},
            json=data,
        )

    def delete_entry(self, token, entry_id, version):
        return self.request(
            "DELETE",
            "/api/v1/collections/" + quote(entry_id, safe=""),
            headers={"Authorization": "Bearer " + token, "If-Match": version},
        )

    def request_loan(self, token, data, operation_key=None):
        headers = {"Authorization": "Bearer " + token}
        if operation_key is not None:
            headers["Idempotency-Key"] = operation_key
        return self.request("POST", "/api/v1/loans", headers=headers, json=data)

    def loans(self, token, **query):
        return self.account_request(
            token, "GET", "/loans", params={k: v for k, v in query.items() if v != ""}
        )

    def loan(self, token, loan_id):
        return self.account_request(token, "GET", "/loans/" + quote(loan_id, safe=""))

    def loan_options(self, token, loan_id):
        return self.account_request(token, "GET", "/loans/" + quote(loan_id, safe="") + "/options")

    def loan_action(self, token, loan_id, action, version, data=None):
        if action not in ("approve", "return", "cancel"):
            raise ValueError("Unsupported loan action")
        return self.request(
            "POST",
            "/api/v1/loans/" + quote(loan_id, safe="") + "/" + action,
            headers={"Authorization": "Bearer " + token, "If-Match": version},
            json=data,
        )

    def reservations(self, token, **query):
        return self.account_request(
            token, "GET", "/reservations", params={k: v for k, v in query.items() if v != ""}
        )

    def request_reservation(self, token, data, operation_key=None):
        headers = {"Authorization": "Bearer " + token}
        if operation_key is not None:
            headers["Idempotency-Key"] = operation_key
        return self.request("POST", "/api/v1/reservations", headers=headers, json=data)

    def cancel_reservation(self, token, reservation_id, version):
        return self.request(
            "POST",
            "/api/v1/reservations/" + quote(reservation_id, safe="") + "/cancel",
            headers={"Authorization": "Bearer " + token, "If-Match": version},
        )

    def import_catalogue(self, token, data, operation_key):
        return self.request(
            "POST",
            "/api/v1/catalogue/import",
            json=data,
            headers={"Authorization": "Bearer " + token, "Idempotency-Key": operation_key},
        )

    def export_catalogue(self, token, format):
        return self.account_request(token, "GET", "/catalogue/export", params={"format": format})

    def statistics(self, token, scope="mine"):
        return self.account_request(token, "GET", "/statistics", params={"scope": scope})

    def recommendations(self, token, genres=()):
        return self.account_request(
            token, "GET", "/recommendations", params=[("genre", genre) for genre in genres]
        )
