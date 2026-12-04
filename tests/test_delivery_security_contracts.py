"""Defensive delivery security contracts verified through Flask test_client."""

import hashlib
import re
from base64 import b64encode
from unittest.mock import Mock

from test_accounts import PROFILE, TOKEN, csrf
from test_accounts import accounts as accounts
from test_enterprise_catalogue import FILM, setup_catalogue
from test_inventory_scan import COPY, SCANNER, copied, manager

from app import create_app
from app.api_client import APIError

BASE_CSP = (
    "default-src 'self'; "
    "img-src 'self' https://upload.wikimedia.org https://thumb.wikimedia.org; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def _inline_style_hash(html):
    assert html.count("<style") == 1
    styles = re.findall(r"<style>(.*?)</style>", html, flags=re.DOTALL)
    assert len(styles) == 1
    return b64encode(hashlib.sha256(styles[0].encode("ascii")).digest()).decode("ascii")


def test_scan_endpoints_enforce_role_matrix_for_visitor_member_and_manager(accounts):
    client, api = accounts
    inspect_url = f"/inventaire/exemplaires/{COPY}/identifier"
    label_url = f"/inventaire/exemplaires/{COPY}/etiquette"
    qr_url = f"/inventaire/exemplaires/{COPY}/etiquette/qr"
    api.inventory_lookup.return_value = copied("on_shelf")

    # Visitor: denied on copy inspection, label, QR, and POST lookup even with valid CSRF.
    for route in (inspect_url, label_url, qr_url):
        assert client.get(route).status_code == 403
    visitor_csrf = csrf(client.get("/connexion"))
    assert client.post(SCANNER, data={"csrf_token": visitor_csrf, "code": COPY}).status_code == 403

    # Authenticated member: still denied on every scan/label/QR entry without touching the API.
    client.set_cookie("cinevault_auth", TOKEN)
    for route in (inspect_url, label_url, qr_url):
        assert client.get(route).status_code == 403
    member_csrf = csrf(client.get("/profil"))
    assert client.post(SCANNER, data={"csrf_token": member_csrf, "code": COPY}).status_code == 403
    api.inventory_lookup.assert_not_called()

    # Manager: allowed on direct copy inspection with scoped security and privacy headers.
    manager(client, api)
    response = client.get(inspect_url)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Permissions-Policy"] == "camera=(self), microphone=()"
    assert COPY in response.text
    assert "En rayon" in response.text
    assert TOKEN.encode() not in response.data
    api.inventory_lookup.assert_called_once_with(TOKEN, COPY)


def test_detail_inventory_read_entry_enforces_visitor_member_manager_boundary(accounts):
    client, api = accounts
    setup_catalogue(api)
    copy_id = FILM["copies"][0]["id"]
    inspect_link = f"/inventaire/exemplaires/{copy_id}/identifier"
    inventory_query = {"return_to": "/films?view=manage&year=2024"}
    api.inventory_work.return_value = {
        **FILM,
        "availability": {
            "total": 1,
            "loaned": 0,
            "free": 1,
            "reserved": 0,
            "available": 1,
            "free_copy_ids": [copy_id],
            "loaned_copy_ids": [],
        },
    }

    # Visitor requesting management return context stays on the public read boundary.
    visitor_page = client.get("/films/film-id", query_string=inventory_query)
    assert visitor_page.status_code == 200
    assert 'class="member-context"' in visitor_page.text
    assert '<div class="back"><a href="/films" tabindex="0">' in visitor_page.text
    assert "/films/film-id/modifier" not in visitor_page.text
    assert inspect_link not in visitor_page.text
    api.inventory_work.assert_not_called()
    api.me.assert_not_called()
    api.get.assert_called_once_with("film-id", include_related=True)

    # Authenticated member also falls back to public read and never queries inventory_work.
    api.get.reset_mock()
    client.set_cookie("cinevault_auth", TOKEN)
    member_page = client.get("/films/film-id", query_string=inventory_query)
    assert member_page.status_code == 200
    assert member_page.headers["Cache-Control"] == "no-store"
    assert 'class="member-context"' in member_page.text
    assert '<div class="back"><a href="/films" tabindex="0">' in member_page.text
    assert "/films/film-id/modifier" not in member_page.text
    assert inspect_link not in member_page.text
    api.inventory_work.assert_not_called()
    api.get.assert_called_once_with("film-id", include_related=True)

    # Manager enters management context and queries the authenticated inventory work endpoint.
    api.get.reset_mock()
    manager(client, api)
    manager_page = client.get("/films/film-id", query_string=inventory_query)
    assert manager_page.status_code == 200
    assert manager_page.headers["Cache-Control"] == "no-store"
    assert 'class="management-context"' in manager_page.text
    assert 'href="/films?view=manage&amp;year=2024"' in manager_page.text
    assert inspect_link in manager_page.text
    api.inventory_work.assert_called_once_with(TOKEN, "film-id")
    api.get.assert_not_called()


def test_enterprise_mutations_reject_missing_and_login_rotated_csrf_tokens(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.inventory_lookup.return_value = copied("on_shelf")

    stale_token = csrf(client.get("/connexion"))
    login = client.post(
        "/connexion",
        data={"csrf_token": stale_token, "username": "alice", "password": "test passphrase 123"},
    )
    assert login.status_code == 303

    api.me.return_value = {**PROFILE, "role": "admin"}
    fresh_token = csrf(client.get("/profil"))
    assert fresh_token != stale_token

    mutations = (
        (
            "/films/film-id/emprunter",
            {"operation_key": "synthetic-loan-operation-123456"},
            api.request_loan,
        ),
        ("/emprunts/loan-id/annuler", {"version": '"loan-version"'}, api.loan_action),
        (
            "/ma-collection/ajouter",
            {"film_id": "film-id", "kind": "favorite", "list_name": ""},
            api.create_entry,
        ),
        ("/ma-collection/entry-id/retirer", {"version": '"entry-version"'}, api.delete_entry),
        (
            "/films/film-id/modifier",
            {
                "version": '"movie-version"',
                "titre": "Dune",
                "annee": "2021",
                "realisateur": "Denis Villeneuve",
                "acteurs": "Acteur",
                "synopsis": "Du sable.",
            },
            api.update,
        ),
        (
            "/films/film-id/exemplaires/copy-id/supprimer",
            {"version": '"copy-version"'},
            api.delete_copy,
        ),
        (SCANNER, {"code": COPY}, api.inventory_lookup),
        ("/emprunts/loan-id/retour", {"version": '"loan-version"'}, api.loan_action),
        (
            "/administration/utilisateurs/user-id",
            {"role": "manager", "enabled": "true"},
            api.update_user,
        ),
    )

    for route, payload, api_method in mutations:
        assert client.post(route, data=payload).status_code == 400
        assert client.post(route, data={**payload, "csrf_token": stale_token}).status_code == 400
        api_method.assert_not_called()

    accepted = client.post(
        "/films/film-id/emprunter",
        data={"csrf_token": fresh_token, "operation_key": "synthetic-loan-operation-123456"},
    )
    assert accepted.status_code == 303
    api.request_loan.assert_called_once_with(
        TOKEN, {"movie_id": "film-id"}, operation_key="synthetic-loan-operation-123456"
    )


def test_password_change_invalidates_previous_csrf_token_even_with_valid_auth_cookie(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    old_token = csrf(client.get("/profil"))

    changed = client.post(
        "/profil/mot-de-passe",
        data={
            "csrf_token": old_token,
            "current_password": "old passphrase",
            "new_password": "new passphrase 123",
            "password_confirmation": "new passphrase 123",
        },
    )
    assert changed.status_code == 303
    assert client.get_cookie("cinevault_auth") is None

    # Presenting a valid auth cookie again still fails until a fresh CSRF session is issued.
    client.set_cookie("cinevault_auth", TOKEN)
    replayed_empty = client.post(
        "/profil", data={"csrf_token": old_token, "display_name": "Stale Alice"}
    )
    assert replayed_empty.status_code == 400

    new_token = csrf(client.get("/profil"))
    assert new_token != old_token
    replayed_rotated = client.post(
        "/profil", data={"csrf_token": old_token, "display_name": "Stale Alice"}
    )
    assert replayed_rotated.status_code == 400
    api.update_profile.assert_not_called()

    accepted = client.post(
        "/profil", data={"csrf_token": new_token, "display_name": "Updated Alice"}
    )
    assert accepted.status_code == 303
    api.update_profile.assert_called_once_with(TOKEN, {"display_name": "Updated Alice"})


def test_csp_scopes_inline_style_hash_to_enterprise_catalogue_and_detail_only(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.inventory_lookup.return_value = copied("on_shelf")

    catalogue = client.get("/films")
    detail = client.get("/films/film-id")
    assert catalogue.status_code == 200 and detail.status_code == 200
    catalogue_hash = _inline_style_hash(catalogue.text)
    detail_hash = _inline_style_hash(detail.text)
    assert catalogue_hash == detail_hash
    expected_scoped_csp = f"{BASE_CSP}; style-src 'self' 'sha256-{catalogue_hash}'"

    for response in (catalogue, detail):
        csp = response.headers["Content-Security-Policy"]
        assert csp == expected_scoped_csp
        assert "'unsafe-inline'" not in csp
        assert "'unsafe-eval'" not in csp
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Referrer-Policy"] == "same-origin"

    for route in ("/", "/explorer", "/seance", "/connexion", "/inscription"):
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers["Content-Security-Policy"] == BASE_CSP
        assert "style-src" not in response.headers["Content-Security-Policy"]
        assert "<style" not in response.text
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Referrer-Policy"] == "same-origin"

    manager(client, api)
    manage_catalogue = client.get("/films?view=manage")
    assert manage_catalogue.status_code == 200
    assert "<style" not in manage_catalogue.text
    assert manage_catalogue.headers["Content-Security-Policy"] == expected_scoped_csp

    for route in ("/profil", SCANNER, f"/inventaire/exemplaires/{COPY}/etiquette"):
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers["Content-Security-Policy"] == BASE_CSP
        assert "style-src" not in response.headers["Content-Security-Policy"]
        assert "<style" not in response.text

    legacy_api = Mock()
    legacy_api.list.return_value = [FILM]
    legacy_api.get.return_value = FILM
    legacy_client = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "synthetic-unit-test-session-key-32-bytes-minimum",
            "ENTERPRISE_ENABLED": False,
            "API_CLIENT": legacy_api,
        }
    ).test_client()
    for route in ("/films", "/films/film-id"):
        response = legacy_client.get(route)
        assert response.status_code == 200
        assert response.headers["Content-Security-Policy"] == BASE_CSP
        assert "style-src" not in response.headers["Content-Security-Policy"]
        assert "<style" not in response.text


def test_permissions_policy_is_absent_globally_and_restricted_to_scanner_views(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.inventory_lookup.return_value = copied("on_shelf")
    api.users.return_value = {"users": [PROFILE], "total": 1, "limit": 50, "offset": 0}

    for route in ("/", "/films", "/films/film-id", "/explorer", "/seance", "/connexion"):
        response = client.get(route)
        assert response.status_code == 200
        assert "Permissions-Policy" not in response.headers

    api.me.return_value = {**PROFILE, "role": "admin"}
    client.set_cookie("cinevault_auth", TOKEN)
    for route in (
        "/profil",
        "/films?view=manage",
        "/emprunts",
        "/reservations",
        "/transfert",
        "/metadonnees",
        "/administration",
        f"/inventaire/exemplaires/{COPY}/etiquette",
        f"/inventaire/exemplaires/{COPY}/etiquette/qr",
    ):
        response = client.get(route)
        assert response.status_code == 200
        assert "Permissions-Policy" not in response.headers

    scanner_get = client.get(SCANNER)
    assert scanner_get.status_code == 200
    assert scanner_get.headers["Permissions-Policy"] == "camera=(self), microphone=()"

    scanner_post = client.post(SCANNER, data={"csrf_token": csrf(scanner_get), "code": COPY})
    assert scanner_post.status_code == 200
    assert scanner_post.headers["Permissions-Policy"] == "camera=(self), microphone=()"

    inspect_get = client.get(f"/inventaire/exemplaires/{COPY}/identifier")
    assert inspect_get.status_code == 200
    assert inspect_get.headers["Permissions-Policy"] == "camera=(self), microphone=()"


def test_member_confidentiality_headers_and_scope_isolation_on_shared_pages(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.me.return_value = {
        **PROFILE,
        "username": "camille",
        "display_name": "Camille Privé",
        "role": "member",
    }

    # Unauthenticated visitor never triggers identity or member-scoped API calls.
    for route in ("/", "/films", "/films/film-id", "/explorer", "/seance"):
        response = client.get(route)
        assert response.status_code == 200
        assert "Camille Privé" not in response.text
        assert "camille" not in response.text
    visitor_detail = client.get("/films/film-id")
    assert "Se connecter pour emprunter ou réserver" in visitor_detail.text
    assert "Ajouter à ma collection" not in visitor_detail.text
    api.me.assert_not_called()
    api.loans.assert_not_called()
    api.reservations.assert_not_called()
    api.collections.assert_not_called()

    # Authenticated member gets no-store on shared views, no bearer leak, and scope=mine only.
    client.set_cookie("cinevault_auth", TOKEN)
    for route in ("/", "/films", "/films/film-id", "/explorer", "/seance"):
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert TOKEN.encode() not in response.data
    api.loans.assert_called_once_with(
        TOKEN, scope="mine", movie_id="film-id", status="open", limit=1
    )
    api.reservations.assert_called_once_with(
        TOKEN, status="waiting", scope="mine", movie_id="film-id"
    )
    api.inventory_work.assert_not_called()

    # Backend error details and tokens are never reflected in rendered error pages.
    api.collections.side_effect = APIError(503, "internal backend diagnostic " + TOKEN)
    failure = client.get("/ma-collection")
    assert failure.status_code == 503
    assert failure.headers["Cache-Control"] == "no-store"
    assert b"internal backend diagnostic" not in failure.data
    assert TOKEN.encode() not in failure.data


def test_malformed_auth_cookie_clears_cookie_and_session_without_querying_api(accounts):
    client, api = accounts
    previous_csrf = csrf(client.get("/connexion"))
    client.set_cookie("cinevault_auth", "invalid-token")

    response = client.get("/profil")
    assert response.status_code == 303
    assert response.headers["Location"].endswith("/connexion")
    assert response.headers["Cache-Control"] == "no-store"
    api.me.assert_not_called()
    assert client.get_cookie("cinevault_auth") is None

    deletion = next(
        cookie
        for cookie in response.headers.getlist("Set-Cookie")
        if cookie.startswith("cinevault_auth=")
    )
    assert "Max-Age=0" in deletion
    assert "HttpOnly" in deletion
    assert "SameSite=Lax" in deletion
    assert "Secure" in deletion

    # Session cleanup during clear_auth invalidates any pre-existing CSRF token.
    rejected = client.post(
        "/connexion",
        data={
            "csrf_token": previous_csrf,
            "username": "alice",
            "password": "test passphrase 123",
        },
    )
    assert rejected.status_code == 400
    api.login.assert_not_called()
