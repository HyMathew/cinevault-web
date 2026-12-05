import re
from urllib.parse import parse_qs, urlsplit

from test_accounts import TOKEN, csrf
from test_accounts import accounts as accounts
from test_enterprise_catalogue import FILM

from app.api_client import APIError

ENTRY = {
    "id": "entry-id",
    "owner_id": "user-id",
    "movie_id": "film-id",
    "kind": "custom",
    "list_name": "<script>private</script>",
    "supports": [],
    "created_at": 0,
    "_etag": '"entry-version"',
}


def test_private_shelves_are_server_rendered_and_creation_requires_csrf(accounts):
    client, api = accounts
    endpoint = "/ma-collection/listes"
    assert client.get(endpoint).status_code == 303
    api.collection_shelves.assert_not_called()
    client.set_cookie("cinevault_auth", TOKEN)
    api.collection_shelves.return_value = {
        "sections": [],
        "custom": [
            {"kind": "custom", "name": "Solo", "count": 1, "film_ids": ["film-id"]},
            {"kind": "custom", "name": "<Privé>", "count": 0, "film_ids": []},
        ],
        "movies": {"film-id": {"title": "Jaquette privée", "id": "film-id"}},
        "total": 2,
        "limit": 12,
        "offset": 0,
        "next_offset": None,
    }
    response = client.get(endpoint)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert "&lt;Privé&gt;" in response.text
    assert 'data-cover-count="0"' in response.text
    assert 'data-cover-count="1"' in response.text
    assert "Jaquette privée" in response.text
    assert "Affiche non disponible" in response.text
    assert "/ma-collection?kind=custom&amp;list_name=Solo" in response.text
    assert client.post(endpoint, data={"name": "Nuit"}).status_code == 400
    api.declare_collection_shelf.assert_not_called()
    assert (
        client.post(
            endpoint, data={"name": " Nuit ", "owner_id": "unrelated", "csrf_token": csrf(response)}
        ).status_code
        == 303
    )
    api.declare_collection_shelf.assert_called_once_with(TOKEN, "Nuit")


def test_personal_pages_require_login_and_escape_private_content(accounts):
    client, api = accounts
    assert client.get("/ma-collection").status_code == 303
    api.collections.assert_not_called()
    client.set_cookie("cinevault_auth", TOKEN)
    api.collections.return_value = {
        "entries": [ENTRY],
        "total": 1,
        "limit": 24,
        "offset": 0,
        "movies": {
            "film-id": {"id": "film-id", "title": "Dune", "director": "Director", "year": 2021}
        },
    }
    response = client.get("/ma-collection?kind=custom")
    assert response.status_code == 200
    assert b"&lt;script&gt;private&lt;/script&gt;" in response.data
    assert b"<script>private</script>" not in response.data
    assert TOKEN.encode() not in response.data
    assert response.headers["Cache-Control"] == "no-store"
    assert b'href="/ma-collection/listes" aria-current="location">Mes listes</a>' in response.data
    api.collections.assert_called_once_with(TOKEN, kind="custom")


def test_private_vault_renders_case_and_direct_actions_only_for_eligible_entries(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    api.collections.return_value = {
        "entries": [dict(ENTRY, kind="owned", list_name="", supports=["dvd", "blu-ray"])],
        "total": 1,
        "limit": 24,
        "offset": 0,
        "movies": {
            "film-id": {
                "id": "film-id",
                "title": "Un <film>",
                "director": "Réalisation",
                "year": 2021,
            }
        },
    }
    response = client.get("/ma-collection?view=list")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert b"data-vault-open hidden" in response.data
    dialogs = re.findall(rb'<dialog\b[^>]*\bclass="([^"]+)"', response.data)
    assert sum(b"vault-dialog" in classes.split() for classes in dialogs) == 1
    assert b"/films/film-id#editions" in response.data
    assert b"/ma-collection/entry-id/modifier" in response.data
    assert b"/ma-collection/entry-id/retirer" in response.data
    assert b'value="&#34;entry-version&#34;"' in response.data
    assert b"Un &lt;film&gt;" in response.data
    assert b"Un <film>" not in response.data
    assert TOKEN.encode() not in response.data
    api.collections.assert_called_once_with(TOKEN)

    api.collections.return_value["entries"] = [dict(ENTRY, kind="favorite", list_name="")]
    response = client.get("/ma-collection")
    assert b"final-vault.js" not in response.data
    assert b"data-vault-open" not in response.data
    assert b"/ma-collection/entry-id/modifier" not in response.data
    assert b"/films/film-id#editions" in response.data
    assert b'aria-current="location"' not in response.data


def test_personal_forms_do_not_relay_owner_and_preserve_errors(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    api.get.return_value = FILM
    token = csrf(client.get("/ma-collection/ajouter?film_id=film-id"))
    body = {
        "csrf_token": token,
        "film_id": "film-id",
        "kind": "owned",
        "list_name": "",
        "supports": ["dvd", "blu-ray"],
        "owner_id": "another-user",
    }
    api.create_entry.return_value = dict(ENTRY, kind="owned", list_name="")
    created = client.post("/ma-collection/ajouter", data=body)
    assert created.status_code == 303
    assert created.headers["Location"] == "/ma-collection"
    api.create_entry.assert_called_once_with(
        TOKEN,
        {"movie_id": "film-id", "kind": "owned", "list_name": "", "supports": ["dvd", "blu-ray"]},
    )
    api.create_entry.side_effect = APIError(409, "duplicate")
    response = client.post("/ma-collection/ajouter", data=body)
    assert response.status_code == 409
    assert "Location" not in response.headers
    assert "déjà".encode() in response.data


def test_personal_edit_and_delete_relay_entity_version(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    api.get.return_value = FILM
    api.collection_entry.return_value = ENTRY
    token = csrf(client.get("/ma-collection/entry-id/modifier"))
    body = {"csrf_token": token, "list_name": "Soirées cinéma", "version": '"entry-version"'}
    api.update_entry.return_value = dict(ENTRY, list_name="Soirées cinéma")
    updated = client.post("/ma-collection/entry-id/modifier", data=body)
    assert updated.status_code == 303
    target = urlsplit(updated.headers["Location"])
    assert target.path == "/ma-collection"
    assert parse_qs(target.query) == {"kind": ["custom"], "list_name": ["Soirées cinéma"]}
    api.update_entry.assert_called_once_with(
        TOKEN, "entry-id", {"list_name": "Soirées cinéma", "supports": []}, '"entry-version"'
    )
    assert (
        client.post(
            "/ma-collection/entry-id/retirer",
            data={"csrf_token": token, "version": '"entry-version"'},
        ).status_code
        == 303
    )
    api.delete_entry.assert_called_once_with(TOKEN, "entry-id", '"entry-version"')
    api.collection_entry.side_effect = APIError(404, "unavailable")
    assert client.get("/ma-collection/foreign-entry/modifier").status_code == 404


def test_custom_list_redirect_uses_the_persisted_name(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    api.get.return_value = FILM
    name = "Été & soirées cinéma"
    saved = dict(ENTRY, list_name=name)
    api.create_entry.return_value = saved
    api.collections.return_value = {
        "entries": [saved],
        "total": 1,
        "limit": 24,
        "offset": 0,
        "movies": {"film-id": {"id": "film-id", "title": "Dune", "year": 2021}},
    }
    form = client.get("/ma-collection/ajouter?film_id=film-id")
    response = client.post(
        "/ma-collection/ajouter",
        data={
            "csrf_token": csrf(form),
            "film_id": "film-id",
            "kind": "custom",
            "list_name": f"  {name}  ",
        },
    )
    assert response.status_code == 303
    target = urlsplit(response.headers["Location"])
    assert target.scheme == target.netloc == ""
    assert target.path == "/ma-collection"
    assert parse_qs(target.query) == {"kind": ["custom"], "list_name": [name]}
    arrival = client.get(response.headers["Location"])
    assert arrival.status_code == 200
    assert arrival.headers["Cache-Control"] == "no-store"
    assert "Votre liste « Été &amp; soirées cinéma » a été mise à jour." in arrival.text
    assert "<strong>1</strong> entrée · Été &amp; soirées cinéma" in arrival.text
    assert '<details class="collection-controls">' in arrival.text
    assert '<option value="custom" selected>' in arrival.text
    assert 'name="list_name" value="Été &amp; soirées cinéma"' in arrival.text
    assert '<a href="/ma-collection/listes" aria-current="location">Mes listes</a>' in arrival.text
    api.collections.assert_called_once_with(TOKEN, kind="custom", list_name=name)
