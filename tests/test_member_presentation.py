"""Presentation choices preserve API queries and role boundaries."""

import re

from test_accounts import PROFILE, TOKEN, csrf
from test_accounts import accounts as accounts
from test_enterprise_catalogue import FILM, setup_catalogue

from app import create_app


def test_member_catalogue_has_film_links_and_explicit_stock(accounts):
    client, api = accounts
    setup_catalogue(api)
    page = client.get("/films").get_data(as_text=True)
    assert "Voir le film" in page
    assert "Affiche non disponible" in page
    assert "1 exemplaire" in page
    assert "Disponibilité à vérifier sur la fiche" in page
    assert "Aucun exemplaire libre hors réservations" not in page
    assert re.search(r'<a[^>]+aria-label="Voir le film : Dune"', page)
    assert 'action="/films#catalogue-results"' in page
    assert 'id="catalogue-results" tabindex="-1" role="status"' in page
    assert len(re.findall(r'href="/films/film-id\?return_to=[^"]+"', page)) == 1
    api.search.assert_called_once_with(include_posters=True, include_availability=True)


def test_catalogue_support_filter_projects_only_that_support(accounts):
    client, api = accounts
    film = {
        **FILM,
        "copy_count": 2,
        "copy_supports": ["dvd", "blu-ray"],
        "available_count": 1,
        "availability_by_support": {"blu-ray": 0, "dvd": 1},
    }
    api.search.return_value = {"films": [film], "limit": 24, "total": 1, "offset": 0}
    bluray = client.get("/films?support=blu-ray")
    assert "Aucun exemplaire libre" in bluray.text
    assert "1 libre" not in bluray.text
    assert "1 libre" in client.get("/films?support=dvd").text
    film.pop("availability_by_support")
    assert "Disponibilité à vérifier sur la fiche" in client.get("/films?support=dvd").text
    assert api.search.call_args.kwargs == {
        "include_posters": True,
        "include_availability": True,
        "include_availability_by_support": True,
        "support": "dvd",
    }


def test_catalogue_displays_public_availability_in_both_views(accounts):
    client, api = accounts
    setup_catalogue(api)
    zero = {**FILM, "id": "zero", "titre": "Autre film", "available_count": 0}
    api.search.return_value = {
        "films": [{**FILM, "available_count": 1}, zero],
        "total": 2,
        "limit": 24,
        "offset": 0,
    }
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    labels = {
        "member": ("1 libre", "Aucun exemplaire libre"),
        "manage": ("1 disponible hors réservations", "Aucun exemplaire libre hors réservations"),
    }
    for view, (available, unavailable) in labels.items():
        page = client.get("/films", query_string={"view": view})
        assert page.status_code == 200
        assert f">{available}<" in page.text
        assert f">{unavailable}<" in page.text
        if view == "member":
            assert "Les exemplaires libres excluent les réservations prioritaires." in page.text
        assert 'href="/films/zero?' in page.text
        assert "Disponibilité à vérifier" not in page.text
    api.loans.assert_not_called()
    api.reservations.assert_not_called()


def test_management_view_is_authorized_and_never_sent_to_api(accounts):
    client, api = accounts
    setup_catalogue(api)
    assert client.get("/films?view=manage").status_code == 403
    client.set_cookie("cinevault_auth", TOKEN)
    assert client.get("/films?view=manage").status_code == 403
    api.me.return_value = {**PROFILE, "role": "manager"}
    page = client.get("/films?view=manage&genre=Drame&sort=-year")
    assert page.status_code == 200
    assert b"Inventaire" in page.data and b"view=manage" in page.data
    assert b"<table" in page.data
    assert re.search(
        r'href="[^"]*view=manage[^"]*genre=Drame[^"]*offset=24#catalogue-results"[^>]*>Suivant',
        page.get_data(as_text=True),
    )
    api.search.assert_called_once_with(
        include_posters=True, include_availability=True, genre="Drame", sort="-year"
    )
    assert client.get("/films?view=unknown").status_code == 422
    assert client.get("/films?view=manage&view=manage").status_code == 422


def test_navigation_distinguishes_profile_and_personal_space(accounts):
    client, api = accounts
    setup_catalogue(api)
    client.set_cookie("cinevault_auth", TOKEN)
    page = client.get("/films").get_data(as_text=True)
    assert re.search(r'<a[^>]+href="/mon-espace"[^>]*>Mon espace</a>', page)
    assert re.search(r'<a[^>]+href="/profil"[^>]*>Mon profil</a>', page)
    assert re.search(r'<a[^>]+href="/films"[^>]+aria-current="page"', page)
    assert re.search(
        r'<details[^>]+data-shell-menu[^>]*>\s*<summary[^>]+aria-label="Mon compte"[^>]*>',
        page,
        re.S,
    )
    assert re.search(
        r'<form method="post" action="/deconnexion">\s*<input[^>]+name="csrf_token"[^>]+value="[^"]+"',
        page,
    )
    assert 'aria-label="Menu de navigation"' in page


def test_film_primary_action_precedes_synopsis_and_management(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.get.return_value = {**FILM, "availability": {"available": 1}}
    client.set_cookie("cinevault_auth", TOKEN)
    api.me.return_value = {**PROFILE, "role": "manager"}
    page = client.get("/films/film-id").get_data(as_text=True)
    assert page.index("Demander un prêt") < page.index("Synopsis")
    assert page.index("Demander un prêt") < page.index("Modifier le film")
    assert 'name="csrf_token"' in page


def test_film_detail_displays_stock_and_keeps_collection_out_of_lending(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.get.return_value = {**FILM, "availability": {"available": 1}}
    client.set_cookie("cinevault_auth", TOKEN)

    page = client.get("/films/film-id").text
    borrowing = page.split('aria-labelledby="borrowing-title"', 1)[1].split("</section>", 1)[0]
    assert "1 exemplaire · Blu-ray" in borrowing
    assert "1 disponible hors réservations." in borrowing
    assert "Demander un prêt" in borrowing
    assert "Ajouter à ma collection" not in borrowing
    assert page.index("Demander un prêt") < page.index('class="detail-artwork"')
    assert "Ajouter à ma collection" in page
    api.get.assert_called_once_with("film-id", include_related=True)


def test_film_without_inventory_can_still_join_the_reservation_queue(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.get.return_value = {**FILM, "copy_count": 0, "copies": [], "copy_supports": []}
    client.set_cookie("cinevault_auth", TOKEN)
    page = client.get("/films/film-id").text
    assert "Aucun exemplaire enregistré. Une réservation vous place dans la file d’attente." in page
    assert "Réserver ce film" in page
    assert "Demander un prêt" not in page


def test_filtered_catalogue_return_stays_local(accounts):
    client, api = accounts
    setup_catalogue(api)
    page = client.get("/films?q=atelier&genre=Drame&sort=-year&limit=12").get_data(as_text=True)
    assert 'name="limit" value="12"' in page
    assert "return_to=" in page
    returned = client.get("/films/film-id?return_to=%2Ffilms%3Fq%3Datelier%26genre%3DDrame")
    assert b'href="/films?q=atelier&amp;genre=Drame"' in returned.data
    for external in (
        "https://example.invalid",
        "//example.invalid",
        "/films-other",
        "/films?unexpected=1",
        "/films?q=a&q=b",
        "/films?q=a#fragment",
        "/films?view=external",
    ):
        returned = client.get("/films/film-id", query_string={"return_to": external})
        assert b'<div class="back"><a href="/films" tabindex="0">' in returned.data
    returned = client.get(
        "/films/film-id", query_string={"return_to": '/films?q="><script>alert(1)</script>'}
    )
    assert b"<script>" not in returned.data
    assert b"&lt;script&gt;" in returned.data


def test_film_back_uses_inventory_context_only_for_management_roles(accounts):
    client, api = accounts
    setup_catalogue(api)
    query = {"return_to": "/films?view=manage&year=2024"}

    public_page = client.get("/films/film-id", query_string=query).text
    assert '<div class="back"><a href="/films" tabindex="0">' in public_page
    assert 'class="member-context"' in public_page

    client.set_cookie("cinevault_auth", TOKEN)
    api.me.return_value = {**PROFILE, "role": "manager"}
    api.inventory_work.return_value = None
    inventory_page = client.get("/films/film-id", query_string=query).text
    assert 'href="/films?view=manage&amp;year=2024"' in inventory_page
    assert 'class="management-context"' in inventory_page
    assert "Retour à l’inventaire" in inventory_page


def test_inventory_returns_from_copy_with_the_filtered_page_and_keeps_loan_state_distinct(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    copy = {**FILM["copies"][0], "condition": "damaged", "location": ""}
    api.inventory_work.return_value = {
        **FILM,
        "copies": [copy],
        "availability": {
            "total": 1,
            "loaned": 1,
            "free": 0,
            "reserved": 0,
            "available": 0,
            "free_copy_ids": [],
            "loaned_copy_ids": [copy["id"]],
        },
    }
    api.search.return_value = {"films": [FILM], "total": 41, "limit": 10, "offset": 10}
    route = "/films?view=manage&support=blu-ray&limit=10&offset=10"
    catalogue = client.get(route)
    assert b"Identifier un exemplaire" in catalogue.data
    assert '<details class="catalogue-filters">' in catalogue.text
    assert re.search(r'inventory-filter-summary">\s*Blu-ray', catalogue.text)
    assert "#catalogue-results" in catalogue.text and "#editions-title" in catalogue.text
    assert "offset=20#catalogue-results" in catalogue.text
    origin = route + "#catalogue-results"
    response = client.get("/films/film-id", query_string={"return_to": origin})
    assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
    record = response.text.split('class="edition-copy"', 1)[1]
    assert "<dt>État matériel</dt><dd>Abîmé</dd>" in record
    assert "<dt>Disponibilité</dt><dd>En prêt</dd>" in record
    assert "Emplacement non renseigné" in record
    assert origin.replace("&", "&amp;") in response.text
    api.inventory_work.assert_called_once_with(TOKEN, "film-id")
    api.get.assert_not_called()
    scan = client.get("/inventaire/identifier", query_string={"return_to": origin})
    assert scan.status_code == 200 and origin.replace("&", "&amp;") in scan.text
    rejected = client.get(
        "/inventaire/identifier", query_string={"return_to": "//example.invalid/films"}
    )
    assert "example.invalid" not in rejected.text


def test_inventory_copy_edit_retains_the_inventoried_work(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    origin = "/films?view=manage&support=blu-ray&limit=8&offset=8#catalogue-results"
    args = {"return_to": origin}
    form = client.get("/films/film-id/exemplaires/copy-id/modifier", query_string=args)
    assert "offset%3D8%23catalogue-results" in form.text
    updated = client.post(
        "/films/film-id/exemplaires/copy-id/modifier",
        query_string=args,
        data={
            "csrf_token": csrf(form),
            "support": "blu-ray",
            "location": "R2",
            "condition": "damaged",
            "version": '"copy-version"',
        },
    )
    assert updated.status_code == 303
    assert "offset%3D8%23catalogue-results" in updated.headers["Location"]
    assert updated.headers["Location"].endswith("#exemplaire-copy-id")


def test_manager_default_lending_context_agrees_with_scope(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    for path in ("/emprunts", "/emprunts?scope=all"):
        page = client.get(path).get_data(as_text=True)
        assert 'class="management-context"' in page
    page = client.get("/emprunts?scope=mine").get_data(as_text=True)
    assert 'class="member-context"' in page


def test_catalogue_refusals_keep_recovery_and_french_context(accounts):
    client, api = accounts
    setup_catalogue(api)
    for path, title, status in (
        ("/films?view=manage", "Accès interdit", 403),
        ("/films?unknown=1", "Données invalides", 422),
    ):
        response = client.get(path)
        assert response.status_code == status
        page = response.get_data(as_text=True)
        assert title in page
        assert "Retour au catalogue" in page
        assert '<html lang="fr">' in page


def test_enterprise_footer_keeps_legacy_route_out_of_member_navigation(accounts):
    client, api = accounts
    setup_catalogue(api)
    page = client.get("/films").get_data(as_text=True)
    assert 'href="/page-simple"' not in page
    assert "Vidéothèque collaborative" in page
    legacy = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "synthetic-legacy-session-key-32-bytes-minimum",
            "API_CLIENT": api,
        }
    )
    api.list.return_value = []
    page = legacy.test_client().get("/films").get_data(as_text=True)
    assert 'href="/page-simple"' in page
    assert legacy.test_client().get("/page-simple").status_code == 200
