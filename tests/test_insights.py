import re

from test_accounts import PROFILE, TOKEN
from test_accounts import accounts as accounts


def test_dashboard_and_recommendation_pages_require_identity(accounts):
    client, api = accounts
    for route in ("/mon-espace", "/decouvrir"):
        assert client.get(route).status_code == 303
    client.set_cookie("cinevault_auth", TOKEN)
    api.statistics.return_value = {
        "catalogue": {
            "movies": 0,
            "copies": 0,
            "available": 0,
            "damaged": 0,
            "held_for_queue": 0,
            "by_support": dict.fromkeys(("numerique", "dvd", "blu-ray", "vhs", "autre"), 0),
            "by_genre": {},
        },
        "personal": {
            "collection_entries": 0,
            "collection_movies": 0,
            "by_kind": dict.fromkeys(("owned", "favorite", "watched", "watchlist", "custom"), 0),
            "by_owned_support": dict.fromkeys(("numerique", "dvd", "blu-ray", "vhs", "autre"), 0),
            "loans": {},
            "overdue": 0,
            "waiting_reservations": 0,
            "activity_retained": 0,
            "activity_last_7_days": 0,
            "recent_activity": [],
        },
    }
    page = client.get("/mon-espace")
    assert page.status_code == 200 and b"Votre espace" in page.data
    assert "Aucune entrée pour le moment." in page.text
    assert "Vos films possédés par support" not in page.text
    assert "Aucun exemplaire." in page.text
    api.statistics.assert_called_once_with(TOKEN, "mine")
    assert page.headers["Cache-Control"] == "no-store"
    assert client.get("/mon-espace?scope=all").status_code == 403
    api.recommendations.return_value = {
        "recommendations": [],
        "personalized": False,
        "total": 0,
        "limit": 12,
        "method": "content-rules-v1",
    }
    page = client.get("/decouvrir?genre=Drame")
    assert page.status_code == 200 and "Aucun film à suggérer".encode() in page.data
    api.recommendations.assert_called_once_with(TOKEN, ["Drame"])
    assert client.get("/decouvrir?owner_id=other").status_code == 422


def test_recommendation_reasons_are_escaped_and_manager_scope_explicit(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    api.me.return_value = {**PROFILE, "role": "manager"}
    api.statistics.return_value = {
        "catalogue": {
            "movies": 1,
            "copies": 1,
            "available": 1,
            "damaged": 0,
            "held_for_queue": 0,
            "by_support": {},
            "by_genre": {},
        },
        "personal": {
            "collection_entries": 0,
            "collection_movies": 0,
            "by_kind": {},
            "by_owned_support": {},
            "loans": {},
            "overdue": 0,
            "waiting_reservations": 0,
            "activity_retained": 0,
            "activity_last_7_days": 0,
            "recent_activity": [],
        },
        "operations": {
            "loans": {"pending": 1, "active": 2, "returned": 3, "cancelled": 0},
            "overdue": 1,
            "waiting_reservations": 0,
            "activity_last_7_days": {},
        },
    }
    operations = client.get("/mon-espace?scope=all")
    assert operations.status_code == 200
    headings = re.findall(r"<h1(?:\s[^>]*)?>(.*?)</h1>", operations.text, re.DOTALL)
    assert [re.sub(r"<[^>]+>", "", heading).strip() for heading in headings] == ["CineVault Studio"]
    assert "Statistiques de la vidéothèque" in operations.text
    assert "Circulation des exemplaires" in operations.text
    assert "Inclus dans les prêts actifs." in operations.text
    assert 'href="/emprunts?scope=all&amp;status=pending"' in operations.text
    assert 'href="/reservations?scope=all&amp;status=waiting"' in operations.text
    assert 'href="/films?view=manage"' in operations.text
    assert '<meter min="0" max="1" value="1"' in operations.text
    studio = re.split(
        r'<div\b[^>]*class="(?:[^"]*\s)?studio(?:\s[^"]*)?"[^>]*>', operations.text, maxsplit=1
    )[1].split("</main>", 1)[0]
    assert "<form" not in studio
    assert "Vos emprunts et réservations" not in operations.text
    api.statistics.assert_called_once_with(TOKEN, "all")
    assert "Disponibilité par support" not in operations.text

    api.statistics.return_value["operations"]["stock_by_support"] = {
        "blu-ray": {
            "total": 1,
            "on_loan": 0,
            "damaged": 0,
            "on_shelf": 1,
            "minimum": 0,
            "maximum": 1,
        },
        "dvd": {"total": 2, "on_loan": 1, "damaged": 0, "on_shelf": 1, "minimum": 0, "maximum": 1},
        **dict.fromkeys(
            ("vhs", "autre", "numerique"),
            {"total": 0, "on_loan": 0, "damaged": 0, "on_shelf": 0, "minimum": 0, "maximum": 0},
        ),
    }
    operations = client.get("/mon-espace?scope=all")
    assert "Disponibilité par support" in operations.text
    assert operations.text.count("0 à 1") == 2
    assert 'href="/films?view=manage&amp;support=blu-ray"' in operations.text
    assert 'href="/films?view=manage&amp;support=vhs"' not in operations.text
    assert "Disponibilité par support" not in client.get("/mon-espace").text
    api.me.return_value = PROFILE
    assert client.get("/mon-espace?scope=all").status_code == 403

    api.recommendations.return_value = {
        "recommendations": [
            {
                "movie": {
                    "id": "movie-id",
                    "title": "<script>film</script>",
                    "year": 2024,
                    "director": "Camille",
                },
                "score": 5,
                "available_copies": 1,
                "reasons": [
                    {"code": "preferred_genre", "label": "<script>reason</script>", "points": 5}
                ],
            }
        ],
        "personalized": True,
        "total": 1,
        "limit": 12,
        "method": "content-rules-v1",
    }
    page = client.get("/decouvrir")
    assert page.status_code == 200 and b"&lt;script&gt;film&lt;/script&gt;" in page.data
    assert b"&lt;script&gt;reason&lt;/script&gt;" in page.data and b"<script>" not in page.data


def test_studio_empty_inventory_and_absent_operations(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    api.me.return_value = {**PROFILE, "role": "admin"}
    api.statistics.return_value = {
        "catalogue": {
            "movies": 0,
            "copies": 0,
            "available": 0,
            "damaged": 0,
            "held_for_queue": 0,
            "by_support": {},
            "by_genre": {},
        }
    }

    page = client.get("/mon-espace?scope=all")

    assert page.status_code == 200
    assert page.headers["Cache-Control"] == "no-store"
    assert "Aucun exemplaire." in page.text
    assert "<meter" not in page.text
    assert "Circulation des exemplaires" not in page.text
    api.statistics.assert_called_once_with(TOKEN, "all")


def test_discovery_exposes_current_genres_and_preserves_result_context(accounts):
    client, api = accounts
    client.set_cookie("cinevault_auth", TOKEN)
    api.recommendations.return_value = {
        "recommendations": [
            {
                "movie": {
                    "id": "film-id",
                    "title": "Les Lueurs",
                    "director": "Camille",
                    "year": 2024,
                },
                "available_copies": 2,
                "score": 7,
                "reasons": [
                    {"code": "similar_director", "label": "Réalisation commune", "points": 2},
                    {"code": "preferred_genre", "label": "Genre choisi : Fantastique", "points": 5},
                ],
            }
        ],
        "personalized": True,
        "total": 1,
        "limit": 12,
        "method": "content-rules-v1",
    }
    api.get.return_value = {
        "id": "film-id",
        "titre": "Les Lueurs",
        "realisateur": "Camille",
        "annee": 2024,
        "acteurs": [],
        "genres": ["Fantastique"],
        "exemplaires": [],
    }
    page = client.get("/decouvrir", query_string=[("genre", " Fantastique "), ("genre", "Drame")])
    assert page.status_code == 200
    api.recommendations.assert_called_once_with(TOKEN, ["Fantastique", "Drame"])
    assert page.headers["Cache-Control"] == "no-store"
    assert 'href="/decouvrir?genre=Drame#suggestions"' in page.text
    assert 'href="/decouvrir?genre=Fantastique#suggestions"' in page.text
    assert page.text.index("Genre choisi : Fantastique") < page.text.index("Réalisation commune")
    assert page.text.count('href="/films/film-id?return_to=') == 1
    detail = client.get(
        "/films/film-id",
        query_string={
            "return_to": "/decouvrir?genre=Fantastique&genre=Drame#suggestions",
        },
    )
    assert b'href="/decouvrir?genre=Fantastique&amp;genre=Drame#suggestions"' in detail.data
    client.delete_cookie("cinevault_auth")
    detail = client.get(
        "/films/film-id", query_string={"return_to": "/decouvrir?genre=Drame#suggestions"}
    )
    assert b'href="/decouvrir?genre=Drame#suggestions"' not in detail.data
