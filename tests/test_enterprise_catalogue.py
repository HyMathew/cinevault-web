import json

from test_accounts import PROFILE, TOKEN, csrf
from test_accounts import accounts as accounts

from app.api_client import APIClient, APIError

FILM = {
    "id": "film-id",
    "titre": "Dune",
    "annee": 2021,
    "realisateur": "Denis Villeneuve",
    "acteurs": ["Acteur"],
    "synopsis": "Du sable.",
    "genres": ["Science-fiction"],
    "support": "blu-ray",
    "copy_count": 1,
    "copy_supports": ["blu-ray"],
    "copies": [
        {
            "id": "copy-id",
            "movie_id": "film-id",
            "support": "blu-ray",
            "location": "A",
            "condition": "good",
            "_etag": '"copy-version"',
        }
    ],
    "_etag": '"movie-version"',
}


def setup_catalogue(api):
    api.search.return_value = {"films": [FILM], "total": 25, "limit": 24, "offset": 0}
    api.get.return_value = FILM
    api.create.return_value = FILM
    api.update.return_value = FILM
    api.copy.return_value = FILM["copies"][0]


def test_public_catalogue_filters_pagination_and_no_management(accounts):
    client, api = accounts
    setup_catalogue(api)
    assert client.get("/").status_code == 200
    page = client.get("/films?genre=Science-fiction&sort=-year")
    assert page.status_code == 200
    assert b"Suivant" in page.data and b"offset=24" in page.data
    assert b"genre=Science-fiction" in page.data
    assert b"Ajouter un film" not in page.data
    assert client.get("/films/film-id").status_code == 200
    assert b"Modifier le film" not in client.get("/films/film-id").data
    assert client.get("/films/nouveau").status_code == 403
    client.set_cookie("cinevault_auth", TOKEN)
    assert client.get("/films/film-id/modifier").status_code == 403


def test_home_prioritizes_two_available_films_and_connects_editorial_groups(accounts):
    client, api = accounts
    rows = [
        {
            **FILM,
            "id": identity,
            "titre": title,
            "annee": year,
            "realisateur": director,
            "genres": [genre],
            "available_count": stock,
        }
        for identity, title, year, director, genre, stock in (
            ("open1", "Sur le quai", 2024, "Ada Test", "Drame", 1),
            ("open2", "Les voix", 2023, "Max Test", "Drame", 2),
            ("actor1", "Le Signal", 2017, "Marie Test", "Documentaire", 0),
            ("actor2", "La Trace", 2002, "Marie Test", "Animation", 0),
            ("theme1", "Ombres portées", 1985, "Tom Test", "Fantastique", 0),
            ("theme2", "Fenêtres", 1955, "Al Test", "Fantastique", 0),
            ("old1", "Le Geste", 1920, "Ari Test", "Comédie", 0),
            ("old2", "Les Docks", 1924, "Lee Test", "Comédie", 0),
            ("rare1", "L’Atelier", 1904, "Ina Test", "Expérimental", 0),
        )
    ]
    api.search.return_value = {"films": rows, "total": len(rows), "limit": 18, "offset": 0}
    page = client.get("/")
    assert page.status_code == 200
    assert "À emprunter" in page.text
    assert 'href="/films?decade=1920"' in page.text
    assert 'href="/films?director=Marie+Test"' in page.text
    assert 'href="/films?genre=Fantastique"' in page.text
    assert 'href="/films?support=blu-ray"' in page.text
    for movie in rows:
        path = f'href="/films/{movie["id"]}'
        assert page.text.count(path + '"') + page.text.count(path + "?") == 1
    assert "Le Geste" in page.text and "Années 1920" in page.text
    api.search.return_value["films"] = list(reversed(rows))
    reversed_page = client.get("/")
    selector = 'class="cinema-shelf editorial-programme"'
    boundary = 'class="cinema-shelf cinema-shelf--available"'
    first = page.text.split(selector, 1)[1].split(boundary, 1)[0]
    second = reversed_page.text.split(selector, 1)[1].split(boundary, 1)[0]
    assert first == second


def test_catalogue_preserves_exact_editorial_filters(accounts):
    client, api = accounts
    setup_catalogue(api)
    page = client.get("/films?director=Denis+Villeneuve&decade=2020&limit=12")
    assert page.status_code == 200
    assert 'name="director" value="Denis Villeneuve"' in page.text
    assert 'name="decade" value="2020"' in page.text
    assert "Réalisé par Denis Villeneuve" in page.text
    api.search.assert_called_once_with(
        include_posters=True,
        include_availability=True,
        director="Denis Villeneuve",
        decade="2020",
        limit="12",
    )


def test_empty_editorial_filter_can_be_discarded(accounts):
    client, api = accounts
    api.search.return_value = {"films": [], "total": 0, "limit": 24, "offset": 0}
    page = client.get("/films?director=Inconnue&decade=2000")
    assert "Aucun film trouvé." in page.text
    assert "Voir tout le catalogue" in page.text


def test_home_keeps_its_primary_page_when_the_archive_is_temporarily_unavailable(accounts):
    client, api = accounts
    primary = {"films": [FILM], "total": 19, "limit": 1, "offset": 0}
    api.search.side_effect = [primary, APIError(502, "Banc temporaire")]
    page = client.get("/")
    assert page.status_code == 200
    assert FILM["titre"] in page.text


def test_film_can_return_to_a_programme_anchor(accounts):
    client, api = accounts
    setup_catalogue(api)
    anchor = "/#programme-film-00000000-0000-4000-8000-000000000001"
    page = client.get("/films/film-id", query_string={"return_to": anchor})
    assert f'href="{anchor}"' in page.text
    assert "Retour au programme" in page.text
    page = client.get("/films/film-id", query_string={"return_to": "/#un-autre-ancrage"})
    assert "Retour au catalogue" in page.text


def test_film_can_return_to_its_title_in_a_filtered_catalogue(accounts):
    client, api = accounts
    setup_catalogue(api)
    catalogue = client.get("/films?q=Dune&display=posters")
    assert 'id="catalogue-film-film-id" tabindex="0"' in catalogue.text
    assert "%23catalogue-film-film-id" in catalogue.text

    return_to = "/films?q=Dune&display=posters#catalogue-film-film-id"
    detail = client.get("/films/film-id", query_string={"return_to": return_to})
    assert 'href="/films?q=Dune&amp;display=posters#catalogue-film-film-id"' in detail.text

    other_title = return_to.replace("#catalogue-film-film-id", "#catalogue-film-another-id")
    detail = client.get("/films/film-id", query_string={"return_to": other_title})
    assert '<a href="/films" tabindex="0">← Retour au catalogue</a>' in detail.text


def test_detail_distinguishes_editions_on_the_same_support_and_legacy_stock(accounts):
    client, api = accounts
    setup_catalogue(api)
    original = FILM["copies"][0]
    api.get.return_value = {
        **FILM,
        "editions": [
            {
                "id": "restored",
                "label": "Intégrale restaurée",
                "support": "blu-ray",
                "publisher": "Éditeur A",
                "publication_year": 2004,
            },
            {"id": "archive", "label": "Archives", "support": "blu-ray"},
        ],
        "copy_count": 3,
        "copies": [
            {**original, "id": "copy-a", "edition_id": "restored"},
            {**original, "id": "copy-old", "location": ""},
            {**original, "id": "copy-b", "location": "B", "edition_id": "archive"},
        ],
    }
    response = client.get("/films/film-id")
    assert response.status_code == 200
    assert (
        'href="#edition-restored"' in response.text and 'href="#edition-archive"' in response.text
    )
    assert "Intégrale restaurée" in response.text and "Archives" in response.text
    assert "Éditeur A" in response.text and "2004" in response.text
    assert "Édition non renseignée" in response.text
    for number, identifier in enumerate(("copy-a", "copy-b", "copy-old"), start=1):
        assert f'href="#exemplaire-{identifier}">Exemplaire {number}</a>' in response.text
    assert 'href="/films/film-id/modifier"' not in response.text


def test_edition_editor_sends_the_film_version_and_keeps_existing_editions(accounts):
    client, api = accounts
    setup_catalogue(api)
    previous = {"id": "restored", "label": "Intégrale restaurée", "support": "blu-ray"}
    api.get.return_value = {**FILM, "editions": [previous]}
    route = "/films/film-id/editions/nouvelle"
    assert client.get(route).status_code == 403
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    token = csrf(client.get(route))
    response = client.post(
        route,
        data={
            "csrf_token": token,
            "version": '"movie-version"',
            "label": "Dossier d’archives",
            "support": "blu-ray",
            "publisher": "",
            "publication_year": "",
            "ean": "",
        },
    )
    assert response.status_code == 303
    sent_id, payload = api.update.call_args.args
    assert sent_id == "film-id" and payload["titre"] == FILM["titre"]
    assert payload["editions"][0] == previous
    new = payload["editions"][1]
    assert set(new) == {"id", "label", "support"} and new["label"] == "Dossier d’archives"
    assert new["id"] != previous["id"]
    assert api.update.call_args.kwargs == {"token": TOKEN, "version": '"movie-version"'}


def test_dossier_compares_editions_without_assigning_a_reserved_copy(accounts):
    client, api = accounts
    original = FILM["copies"][0]
    api.get.return_value = {
        **FILM,
        "editions": [
            {"id": "a", "label": "Chronique", "support": "blu-ray", "publisher": "Atelier A"},
            {"id": "b", "label": "Archives", "support": "blu-ray"},
            {"id": "c", "label": "Dossier", "support": "dvd"},
        ],
        "copies": [
            {**original, "id": "copy-a", "edition_id": "a"},
            {**original, "id": "copy-b", "edition_id": "b"},
            {
                **original,
                "id": "copy-c",
                "edition_id": "c",
                "support": "dvd",
                "condition": "damaged",
            },
        ],
        "copy_count": 3,
        "availability": {
            "free_copy_ids": ["copy-a", "copy-b"],
            "reserved": 1,
            "total": 3,
            "available": 1,
        },
    }
    page = client.get("/films/film-id?compare_a=b&compare_b=c")
    assert page.status_code == 200
    assert 'id="edition-comparison"' in page.text
    assert '<option value="b" selected>Archives</option>' in page.text
    assert '<option value="c" selected>Dossier</option>' in page.text
    assert "0 à 1 selon la file" in page.text
    assert "En rayon · attribution selon la file" in page.text
    assert "Indisponible · abîmé" in page.text
    stale = client.get("/films/film-id?compare_a=a&compare_b=removed")
    assert stale.status_code == 200
    assert '<option value="b" selected>Archives</option>' in stale.text


def test_edition_inspector_uses_physical_editions_and_the_real_dossier_anchors(accounts):
    client, api = accounts
    api.get.return_value = {
        **FILM,
        "editions": [
            {"id": "blu-original", "label": "Édition <Archives>", "support": "blu-ray"},
            {
                "id": "blu-restored",
                "label": "Restauration",
                "support": "blu-ray",
                "publisher": "Atelier A",
            },
            {"id": "stream", "label": "Dossier numérique", "support": "numerique"},
        ],
    }
    page = client.get("/films/film-id")
    assert page.status_code == 200
    assert page.text.count("data-open-edition-case=") == 2
    assert page.text.count('id="edition-case-dialog"') == 1
    assert "Représentation graphique CineVault" in page.text
    assert 'data-anchor="edition-blu-original"' in page.text
    assert "Édition &lt;Archives&gt;" in page.text and "Édition <Archives>" not in page.text
    assert "edition-inspector.js" in page.text
    assert "unsafe-inline" not in page.headers["Content-Security-Policy"]
    api.get.return_value = FILM
    assert "edition-inspector.js" not in client.get("/films/film-id").text


def test_atlas_exposes_gaps_and_keeps_decade_filter_local(accounts):
    client, api = accounts
    older = {**FILM, "id": "older", "titre": "Un film de 1902", "annee": 1902}
    newer = {**FILM, "id": "newer", "titre": "Un film de 1929", "annee": 1929, "available_count": 1}
    api.search.return_value = {"films": [older, newer], "total": 2, "limit": 100, "offset": 0}
    page = client.get("/explorer?decade=1920")
    assert page.status_code == 200
    assert b"1910" in page.data and b"0 film" in page.data
    assert b"Un film de 1929" in page.data and b"Un film de 1902" not in page.data
    assert "decade" not in api.search.call_args.kwargs
    assert client.get("/explorer?decade=1929").status_code == 422
    assert client.get("/explorer?available=1").status_code == 200
    page = client.get("/explorer?available=1")
    assert b"Un film de 1929" in page.data and b"Un film de 1902" not in page.data


def test_screening_skips_unknown_duration_and_reads_public_stock(accounts, monkeypatch):
    client, api = accounts
    short = {
        **FILM,
        "id": "short",
        "titre": "Court",
        "available_count": 1,
        "availability_by_support": {"blu-ray": 1},
    }
    unknown = {**short, "id": "unknown", "titre": "Duree inconnue"}
    reserved = {
        **short,
        "id": "reserved",
        "titre": "Reserve",
        "available_count": 0,
        "availability_by_support": {"blu-ray": 0},
    }
    dvd = {**reserved, "id": "dvd", "titre": "DVD seulement", "available_count": 1}
    unchecked = {**FILM, "id": "unchecked", "titre": "Sans stock par support", "available_count": 1}
    api.search.return_value = {
        "films": [short, unknown, reserved, dvd, unchecked],
        "total": 5,
        "limit": 100,
        "offset": 0,
    }
    monkeypatch.setitem(
        client.application.jinja_env.globals,
        "demo_media_for",
        lambda film: {"runtime": 12} if film["id"] != "unknown" else None,
    )
    page = client.get("/seance?duration=20&available=1&support=blu-ray")
    assert page.status_code == 200
    assert b"12 min sur 20 min" in page.data and b"1 film pour cette" in page.data
    assert b"Duree inconnue" not in page.data and b">Reserve<" not in page.data
    assert "Jusqu’à 1 prêt possible en Blu-ray" in page.text
    assert "DVD seulement" not in page.text and "Sans stock par support" not in page.text
    assert "disponibilité inconnue" in page.text
    assert api.search.call_args.kwargs["support"] == "blu-ray"
    assert api.search.call_args.kwargs["include_availability_by_support"] is True
    page = client.get("/explorer?available=1&support=blu-ray")
    assert "Prêt possible en Blu-ray" in page.text
    assert "DVD seulement" not in page.text and "Sans stock par support" not in page.text
    assert client.get("/seance?available=2").status_code == 422
    assert client.get("/seance?duration=90&duration=120").status_code == 422


def test_screening_pages_candidates_even_when_current_page_has_no_matches(accounts, monkeypatch):
    client, api = accounts
    film = {
        **FILM,
        "id": "candidate",
        "titre": "Une durée courte",
        "genres": [],
        "available_count": 1,
        "availability_by_support": {"blu-ray": 1},
    }
    reject = {
        **film,
        "id": "unavailable",
        "available_count": 0,
        "availability_by_support": {"blu-ray": 0},
    }
    api.search.side_effect = lambda **kwargs: {
        "films": [film] if kwargs["offset"] == 120 else [reject] * kwargs["limit"],
        "offset": kwargs["offset"],
        "limit": kwargs["limit"],
        "total": 121,
    }
    monkeypatch.setitem(
        client.application.jinja_env.globals, "demo_media_for", lambda row: {"runtime": 15}
    )
    params = {"duration": "20", "support": "blu-ray", "available": "1"}
    first = client.get("/seance", query_string=params)
    assert first.status_code == 200 and "0 films pour cette séance sur cette page" in first.text
    assert "Aucun film de cette page ne répond aux critères" in first.text
    assert "offset=24#screening-results" in first.text
    later = client.get("/seance", query_string={**params, "offset": "120"})
    assert later.status_code == 200 and "1 film pour cette séance sur cette page" in later.text
    assert "Une durée courte" in later.text and "Genre non renseigné" in later.text
    assert "Jusqu’à 1 prêt possible en Blu-ray" in later.text
    assert "121 à 121 sur 121" in later.text and "offset=96#screening-results" in later.text
    assert "Page suivante" not in later.text
    assert api.search.call_args.kwargs["offset"] == 120
    assert client.get("/seance?offset=24").status_code == 422
    for bad in ("-1", "10001", "200000", "1.5"):
        assert client.get("/seance", query_string={**params, "offset": bad}).status_code == 422


def test_screening_explains_unavailable_and_unknown_support_without_availability_filter(accounts):
    client, api = accounts
    unavailable = {
        **FILM,
        "id": "unavailable",
        "titre": "Pas de Blu-ray libre",
        "available_count": 1,
        "availability_by_support": {"blu-ray": 0},
    }
    unknown = {**FILM, "id": "unknown", "titre": "Projection absente", "genres": []}
    api.search.return_value = {
        "films": [unavailable, unknown],
        "total": 2,
        "limit": 24,
        "offset": 0,
    }
    page = client.get("/seance?support=blu-ray")
    assert page.status_code == 200
    assert "Aucun prêt possible en Blu-ray" in page.text
    assert "Disponibilité inconnue" in page.text
    assert "Genre non renseigné" in page.text
    assert "Non renseigné min" not in page.text


def test_detail_keeps_discovery_return_local_with_known_filters(accounts):
    client, api = accounts
    setup_catalogue(api)
    atlas = client.get(
        "/films/film-id", query_string={"return_to": "/explorer?decade=1900&genre=Drame"}
    )
    assert b'href="/explorer?decade=1900&amp;genre=Drame"' in atlas.data
    selection = client.get("/films/film-id", query_string={"return_to": "/seance?duration=20"})
    assert b'href="/seance?duration=20"' in selection.data
    selection = client.get(
        "/films/film-id",
        query_string={"return_to": "/seance?duration=20&offset=120#screening-results"},
    )
    assert b'href="/seance?duration=20&amp;offset=120#screening-results"' in selection.data
    pivot = "013ad74e-326e-4c3c-a5e4-c7079890da75"
    atlas_return = f"/explorer?pivot={pivot}&via=actor:Eric+Campbell#atlas-film-film-id"
    anchored_atlas = client.get("/films/film-id", query_string={"return_to": atlas_return})
    assert f'href="{atlas_return.replace("&", "&amp;")}"' in anchored_atlas.text
    for target in (
        "/explorer#atlas-film-film-id",
        f"/explorer?pivot={pivot}#atlas-film-other",
        "//example.org/explorer",
        "/explorer?view=manage",
        "/seance?duration=20&duration=45",
    ):
        rejected = client.get("/films/film-id", query_string={"return_to": target})
        assert b"Retour au catalogue" in rejected.data and b'href="/films"' in rejected.data


def test_atlas_preserves_pivot_and_explains_exact_credits(accounts):
    client, api = accounts
    pivot = {
        **FILM,
        "id": "013ad74e-326e-4c3c-a5e4-c7079890da75",
        "titre": "Charlot patine",
        "annee": 1916,
        "acteurs": ["Eric Campbell"],
    }
    neighbor = {
        **pivot,
        "id": "142ab303-fea9-4e43-8aea-a900c73086db",
        "titre": "Charlot chef de rayon",
    }
    api.atlas_pivot.return_value = pivot
    api.search.return_value = {"films": [pivot, neighbor], "total": 2, "limit": 100, "offset": 0}
    query = {"pivot": pivot["id"], "via": "actor:Eric Campbell"}
    page = client.get("/explorer", query_string=query)
    assert page.status_code == 200
    assert "Interprète en commun · Eric Campbell" in page.text
    assert "Charlot chef de rayon" in page.text
    assert 'aria-label="Films reliés à Charlot patine"' in page.text
    for work in (pivot, neighbor):
        anchor = f"atlas-film-{work['id']}"
        assert f'id="{anchor}"' in page.text
        assert f"%23{anchor}" in page.text
    assert f"pivot={neighbor['id']}" in page.text
    assert api.search.call_args.kwargs["actor"] == "Eric Campbell"
    assert "pivot" not in api.search.call_args.kwargs
    assert (
        client.get("/explorer", query_string={**query, "via": "actor:Charlie Chaplin"}).status_code
        == 422
    )
    assert client.get("/explorer", query_string={"via": "decade"}).status_code == 422


def test_screening_requests_a_server_side_decade(accounts):
    client, api = accounts
    api.search.return_value = {
        "films": [{**FILM, "available_count": 1}],
        "total": 1,
        "limit": 100,
        "offset": 0,
    }
    page = client.get("/seance?decade=2020")
    assert page.status_code == 200 and "Années 2020" in page.text
    assert api.search.call_args.kwargs["decade"] == "2020"
    assert client.get("/seance?decade=2021").status_code == 422


def test_manager_forms_relay_version_and_preserve_stale_edits(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    page = client.get("/films/film-id/modifier")
    assert page.status_code == 200 and b'name="version"' in page.data
    assert b'name="support"' not in page.data  # copies are edited separately
    token = csrf(page)
    body = {
        "csrf_token": token,
        "version": '"movie-version"',
        "titre": "Dune modifié",
        "annee": "2021",
        "realisateur": "Denis Villeneuve",
        "acteurs": "Acteur",
        "synopsis": "Texte saisi",
        "genres": ["Science-fiction", "Drame"],
    }
    assert client.post("/films/film-id/modifier", data=body).status_code == 303
    assert api.update.call_args.kwargs == {"token": TOKEN, "version": '"movie-version"'}
    assert api.update.call_args.args[1]["genres"] == ["Science-fiction", "Drame"]
    api.update.side_effect = APIError(412, "stale")
    page = client.post("/films/film-id/modifier", data=body)
    assert page.status_code == 412 and b"Texte saisi" in page.data
    assert "Dune modifié".encode() in page.data
    assert client.get("/films/film-id/supprimer").status_code == 200
    assert b">Confirmer la suppression</button>" not in client.get("/films/film-id/supprimer").data


def test_copy_management_forms_and_movie_binding(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    token = csrf(client.get("/films/film-id/exemplaires/nouveau"))
    body = {
        "csrf_token": token,
        "support": "dvd",
        "location": "Rayon B",
        "condition": "good",
        "operation_key": "synthetic-copy-operation-123456",
    }
    assert client.post("/films/film-id/exemplaires/nouveau", data=body).status_code == 303
    api.create_copy.assert_called_once_with(
        TOKEN,
        {"movie_id": "film-id", "support": "dvd", "location": "Rayon B", "condition": "good"},
        operation_key=body["operation_key"],
    )
    page = client.get("/films/film-id/exemplaires/copy-id/modifier")
    assert page.status_code == 200
    assert (
        client.post(
            "/films/film-id/exemplaires/copy-id/modifier",
            data={**body, "version": '"copy-version"'},
        ).status_code
        == 303
    )
    api.update_copy.assert_called_once_with(
        TOKEN,
        "copy-id",
        {"support": "dvd", "location": "Rayon B", "condition": "good"},
        '"copy-version"',
    )
    assert (
        client.post(
            "/films/film-id/exemplaires/copy-id/supprimer",
            data={"csrf_token": token, "version": '"copy-version"'},
        ).status_code
        == 303
    )
    api.delete_copy.assert_called_once_with(TOKEN, "copy-id", '"copy-version"')
    api.copy.return_value = {**FILM["copies"][0], "movie_id": "another-film"}
    assert client.get("/films/film-id/exemplaires/copy-id/modifier").status_code == 404


def test_enterprise_client_sends_version_and_canonical_metadata(monkeypatch):
    calls = []

    class Response:
        status_code = 200

        def json(self):
            return {
                "id": "film-id",
                "title": "Dune",
                "year": 2021,
                "director": "Denis Villeneuve",
                "actors": [],
                "synopsis": "Synopsis",
                "genres": [],
                "_etag": '"next"',
            }

    def request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return Response()

    monkeypatch.setattr("requests.request", request)
    client = APIClient("http://api", enterprise=True)
    data = {
        "titre": "Dune",
        "annee": 2021,
        "realisateur": "Denis Villeneuve",
        "acteurs": [],
        "synopsis": "Synopsis",
        "genres": [],
        "support": "dvd",
    }
    assert client.update("film-id", data, TOKEN, '"old"')["titre"] == "Dune"
    assert calls[0][0:2] == ("PUT", "http://api/api/v1/movies/film-id")
    assert calls[0][2]["headers"] == {
        "Authorization": "Bearer " + TOKEN,
        "If-Match": '"old"',
        "Content-Type": "application/json",
    }
    assert "support" not in json.loads(calls[0][2]["data"])


def test_copy_timeout_preserves_operation_key_without_automatic_retry(accounts):
    client, api = accounts
    setup_catalogue(api)
    api.me.return_value = {**PROFILE, "role": "manager"}
    client.set_cookie("cinevault_auth", TOKEN)
    page = client.get("/films/film-id/exemplaires/nouveau")
    import re

    key = re.search(rb'name="operation_key" value="([^"]+)"', page.data).group(1).decode()
    api.create_copy.side_effect = APIError(503, "uncertain")
    response = client.post(
        "/films/film-id/exemplaires/nouveau",
        data={
            "csrf_token": csrf(page),
            "operation_key": key,
            "support": "dvd",
            "location": "Saved value",
            "condition": "good",
        },
    )
    assert (
        response.status_code == 503
        and key.encode() in response.data
        and b"Saved value" in response.data
    )
    assert api.create_copy.call_count == 1
