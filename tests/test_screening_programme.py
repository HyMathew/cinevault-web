"""Contract tests for the native Feuille de cabine route (/seance/programme)."""

import re
from unittest.mock import Mock

from test_accounts import PROFILE, TOKEN
from test_accounts import accounts as accounts
from test_delivery_security_contracts import BASE_CSP
from test_enterprise_catalogue import FILM

from app import create_app

FIRST = {
    **FILM,
    "id": "film-a",
    "titre": "Le Voyage dans la Lune",
    "annee": 1902,
    "realisateur": "Georges Méliès",
}
SECOND = {
    **FILM,
    "id": "film-b",
    "titre": "Metropolis",
    "annee": 1927,
    "realisateur": "Fritz Lang",
}
UNKNOWN = {
    **FILM,
    "id": "film-c",
    "titre": "Film sans durée",
    "annee": 1920,
    "realisateur": "Alice Guy",
}
ZERO = {
    **FILM,
    "id": "film-d",
    "titre": "Durée zéro invalide",
    "annee": 1921,
    "realisateur": "Louis Feuillade",
}


def _catalogue(api, films):
    api.search.return_value = {"films": films, "total": len(films), "limit": 100, "offset": 0}


def _main_html(html):
    return html.split("<main", 1)[1].split("</main>", 1)[0]


def _select_block(html, select_id):
    match = re.search(rf'<select[^>]*id="{re.escape(select_id)}"[^>]*>.*?</select>', html, re.S)
    assert match is not None, f"Missing select #{select_id}"
    return match.group(0)


def test_screening_and_programme_navigation_has_single_clear_links(accounts):
    client, api = accounts
    _catalogue(api, [FIRST, SECOND])

    screening = client.get("/seance")
    assert screening.status_code == 200
    assert screening.headers["Content-Security-Policy"] == BASE_CSP
    screening_main = _main_html(screening.text)
    assert screening_main.count('href="/seance/programme"') == 1
    assert '>Feuille de cabine</a>' in screening_main

    programme = client.get("/seance/programme")
    assert programme.status_code == 200
    programme_main = _main_html(programme.text)
    assert programme_main.count('href="/seance"') == 1
    assert "← Retour à la séance" in programme_main
    assert "Composer une séance" not in programme_main
    assert "<h1>Feuille de cabine</h1>" in programme_main

    first_select = _select_block(programme_main, "programme-first")
    second_select = _select_block(programme_main, "programme-second")
    intermission_select = _select_block(programme_main, "programme-intermission")
    assert "required" in first_select and "aria-invalid" not in first_select
    assert "required" in second_select and "aria-invalid" not in second_select
    assert '<option value="10" selected>' in intermission_select


def test_screening_programme_orders_two_titles_with_justified_total(accounts, monkeypatch):
    client, api = accounts
    _catalogue(api, [FIRST, SECOND])
    api.get.return_value = FIRST
    monkeypatch.setitem(
        client.application.jinja_env.globals,
        "demo_media_for",
        lambda film: {"runtime": 14 if film["id"] == "film-a" else 145},
    )

    page = client.get("/seance/programme?first=film-a&second=film-b&intermission=15")
    assert page.status_code == 200
    assert page.headers["Content-Security-Policy"] == BASE_CSP
    assert "<style" not in page.text
    assert 'href="/static/screening-programme.css"' in page.text
    assert _main_html(page.text).count('href="/seance"') == 1
    sheet = page.text.split('class="cabin-sequence"', 1)[1].split("</ol>", 1)[0]
    assert (
        sheet.index(">01<")
        < sheet.index("Le Voyage dans la Lune")
        < sheet.index("Entracte · 15 min")
        < sheet.index(">02<")
        < sheet.index("Metropolis")
    )
    assert "2 h 54 · 174 min" in page.text
    assert "14 min + 15 min d’entracte + 145 min" in page.text
    assert "0 → 14 min" in sheet and "14 → 29 min" in sheet and "29 → 174 min" in sheet
    assert (
        'href="/seance/programme?first=film-b&amp;second=film-a&amp;intermission=15"'
        in page.text
    )
    assert api.search.call_args.kwargs == {"include_posters": True, "sort": "title", "limit": 100}
    api.loans.assert_not_called()
    api.reservations.assert_not_called()

    zero_break = client.get("/seance/programme?first=film-a&second=film-b&intermission=0")
    assert zero_break.status_code == 200
    assert "Sans entracte (0 min)" in zero_break.text
    assert "14 min + 0 min d’entracte + 145 min" in zero_break.text
    assert "2 h 39 · 159 min" in zero_break.text

    detail = client.get(
        "/films/film-a",
        query_string={"return_to": "/seance/programme?first=film-a&second=film-b&intermission=15"},
    )
    assert detail.status_code == 200
    assert "Retour à la feuille de cabine" in detail.text
    assert (
        'href="/seance/programme?first=film-a&amp;second=film-b&amp;intermission=15"'
        in detail.text
    )
    rejected = client.get("/films/film-a", query_string={"return_to": "/seance/programme?extra=1"})
    assert 'href="/films"' in rejected.text

    with client.get("/static/screening-programme.css") as css:
        assert css.status_code == 200 and b"@media print" in css.data


def test_screening_programme_same_title_renders_contextual_accessible_422(accounts):
    client, api = accounts
    _catalogue(api, [FIRST, SECOND])

    page = client.get("/seance/programme?first=film-a&second=film-a&intermission=20")
    assert page.status_code == 422
    assert page.headers["Content-Security-Policy"] == BASE_CSP
    assert page.headers["X-Content-Type-Options"] == "nosniff"
    assert page.headers["Referrer-Policy"] == "same-origin"
    assert "<style" not in page.text

    main = _main_html(page.text)
    assert 'id="programme-error" role="alert"' in main
    assert "Choisissez deux films différents" in main
    assert "Le Voyage dans la Lune" in main
    assert 'class="cabin-sequence"' not in main
    assert "Inverser l’ordre" not in main
    assert 'class="cabin-reset" href="/seance/programme"' in main

    first_select = _select_block(main, "programme-first")
    second_select = _select_block(main, "programme-second")
    intermission_select = _select_block(main, "programme-intermission")
    assert 'aria-invalid="true"' in first_select
    assert 'aria-describedby="programme-error"' in first_select
    assert '<option value="film-a" selected>' in first_select
    assert 'aria-invalid="true"' in second_select
    assert 'aria-describedby="programme-error"' in second_select
    assert '<option value="film-a" selected>' in second_select
    assert '<option value="20" selected>' in intermission_select

    api.me.return_value = {**PROFILE, "role": "member"}
    client.set_cookie("cinevault_auth", TOKEN)
    member_error = client.get("/seance/programme?first=film-a&second=film-a&intermission=20")
    assert member_error.status_code == 422
    assert member_error.headers["Cache-Control"] == "no-store"
    assert TOKEN.encode() not in member_error.data

    _catalogue(api, [FIRST])
    single_film_error = client.get("/seance/programme?first=film-a&second=film-a")
    assert single_film_error.status_code == 422
    assert 'id="programme-error"' not in single_film_error.text


def test_screening_programme_distinguishes_unknown_duration_from_zero(accounts, monkeypatch):
    client, api = accounts
    _catalogue(api, [FIRST, UNKNOWN, ZERO])
    runtimes = {"film-a": {"runtime": 62}, "film-c": None, "film-d": {"runtime": 0}}
    monkeypatch.setitem(
        client.application.jinja_env.globals,
        "demo_media_for",
        lambda film: runtimes.get(film["id"]),
    )

    for second_id in ("film-c", "film-d"):
        page = client.get(f"/seance/programme?first=film-a&second={second_id}&intermission=10")
        assert page.status_code == 200
        assert "62 min (corpus de démonstration)" in page.text
        assert "Durée non renseignée" in page.text
        assert "Non calculable" in page.text
        assert "aucune durée totale promise" in page.text
        assert "Entracte · 10 min" in page.text
        assert "72 min" not in page.text
        assert "0 → 62 min" not in page.text


def test_screening_programme_rejects_missing_or_invalid_identities_and_keeps_roles(accounts):
    client, api = accounts
    _catalogue(api, [FIRST, SECOND])

    for invalid in (
        "/seance/programme?first=inconnu&second=film-b",
        "/seance/programme?first=film-a&second=inconnu",
        "/seance/programme?first=film-a",
        "/seance/programme?second=film-b",
        "/seance/programme?first=film-a&second=film-b&intermission=99",
        "/seance/programme?first=film-a&second=film-b&intermission=05",
        "/seance/programme?first=film-a&second=film-b&intermission=-5",
        "/seance/programme?first=film-a&second=film-b&extra=1",
        "/seance/programme?first=film-a&first=film-b&second=film-b",
    ):
        response = client.get(invalid)
        assert response.status_code == 422
        assert 'id="programme-error"' not in response.text

    api.me.assert_not_called()
    api.me.return_value = {**PROFILE, "role": "member"}
    client.set_cookie("cinevault_auth", TOKEN)
    member_page = client.get("/seance/programme?first=film-a&second=film-b&intermission=10")
    assert member_page.status_code == 200
    assert member_page.headers["Cache-Control"] == "no-store"
    assert TOKEN.encode() not in member_page.data

    legacy_client = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "synthetic-unit-test-session-key-32-bytes-minimum",
            "ENTERPRISE_ENABLED": False,
            "API_CLIENT": Mock(),
        }
    ).test_client()
    assert legacy_client.get("/seance/programme").status_code == 404


def test_screening_programme_renders_cleanly_without_data(accounts):
    client, api = accounts

    _catalogue(api, [FIRST, SECOND])
    unselected = client.get("/seance/programme")
    assert unselected.status_code == 200
    assert "Choisissez deux titres pour composer la feuille" in unselected.text
    assert 'class="cabin-sequence"' not in unselected.text

    _catalogue(api, [])
    empty = client.get("/seance/programme")
    assert empty.status_code == 200
    assert "Catalogue insuffisant pour un double programme" in empty.text
    assert _main_html(empty.text).count('href="/seance"') == 1
    assert client.get("/seance/programme?first=film-a&second=film-b").status_code == 422
