"""Targeted contract tests for the optional Atlas relational chronology panel."""

import gzip
import hashlib
import re
from pathlib import Path

from flask import render_template
from test_accounts import accounts as accounts
from test_delivery_security_contracts import BASE_CSP
from test_enterprise_catalogue import FILM, setup_catalogue

STATIC_DIR = Path(__file__).resolve().parent.parent / "app" / "static"

PIVOT_ID = "013ad74e-326e-4c3c-a5e4-c7079890da75"
NEIGHBOR_A_ID = "142ab303-fea9-4e43-8aea-a900c73086db"
NEIGHBOR_B_ID = "242ab303-fea9-4e43-8aea-a900c73086db"
NEIGHBOR_C_ID = "342ab303-fea9-4e43-8aea-a900c73086db"


def _movie(film_id, titre, annee, *, realisateur="Charlie Chaplin", acteurs=("Eric Campbell",)):
    return {
        **FILM,
        "id": film_id,
        "titre": titre,
        "annee": annee,
        "realisateur": realisateur,
        "acteurs": list(acteurs),
        "genres": ["Comédie"],
    }


def test_zero_chronology_or_d3_assets_on_home_and_explorer_without_pivot(accounts):
    client, api = accounts
    setup_catalogue(api)
    chaplin = _movie(PIVOT_ID, "Charlot patine", 1916)
    api.search.return_value = {"films": [chaplin], "total": 1, "limit": 100, "offset": 0}

    for route in ("/", "/explorer", "/explorer?decade=1910"):
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers["Content-Security-Policy"] == BASE_CSP
        assert "atlas-d3-7.9.2.min.js" not in response.text
        assert "atlas-chronology.js" not in response.text
        assert "atlas-chronology.css" not in response.text
        assert "Situer les films dans le temps" not in response.text


def test_pivot_same_year_chaplin_panel_is_optional_csp_clean_and_lazy(accounts):
    client, api = accounts
    pivot = _movie(PIVOT_ID, "Charlot patine", 1916)
    neighbor = _movie(NEIGHBOR_A_ID, "Charlot chef de rayon", 1916)
    api.atlas_pivot.return_value = pivot
    api.search.return_value = {"films": [pivot, neighbor], "total": 2, "limit": 100, "offset": 0}

    response = client.get(
        "/explorer",
        query_string={"pivot": PIVOT_ID, "via": "actor:Eric Campbell", "genre": "Comédie"},
    )
    assert response.status_code == 200
    assert response.headers["Content-Security-Policy"] == BASE_CSP
    assert "<style" not in response.text
    assert 'style="' not in response.text

    # External panel assets only; D3 vendor bundle is NOT loaded by any <script> tag on page load.
    assert '<link rel="stylesheet" href="/static/atlas-chronology.css">' in response.text
    assert '<script src="/static/atlas-chronology.js" defer></script>' in response.text
    assert not re.search(r"<script[^>]+atlas-d3-7\.9\.2\.min\.js", response.text)
    assert 'data-d3-src="/static/vendor/atlas-d3-7.9.2.min.js"' in response.text

    # Native closed details/summary and truthful same-year Chaplin summary without JS.
    assert re.search(r"<details\b(?![^>]*\bopen\b)[^>]*data-atlas-chronology", response.text)
    assert "<summary>Situer les films dans le temps</summary>" in response.text
    assert "tous sortis en 1916 (écart de 0 an)" in response.text
    assert "Plus anciens : <strong>0</strong>" in response.text
    assert "Même année (1916) : <strong>1</strong>" in response.text
    assert "Plus récents : <strong>0</strong>" in response.text

    # Existing relation, filters, and Jinja navigation links remain intact.
    assert "Interprète en commun · Eric Campbell" in response.text
    assert f'href="/films/{NEIGHBOR_A_ID}?' in response.text
    assert f"pivot={NEIGHBOR_A_ID}" in response.text
    assert "genre=Com" in response.text
    assert api.search.call_count == 1


def test_pivot_mixed_years_and_single_neighbor_counts_match_list(accounts):
    client, api = accounts
    pivot = _movie(PIVOT_ID, "Charlot patine", 1916)
    older = _movie(NEIGHBOR_A_ID, "Charlot boxeur", 1915)
    same = _movie(NEIGHBOR_B_ID, "Charlot chef de rayon", 1916)
    newer = _movie(NEIGHBOR_C_ID, "Le Kid", 1921)
    api.atlas_pivot.return_value = pivot
    api.search.return_value = {
        "films": [older, pivot, same, newer],
        "total": 4,
        "limit": 100,
        "offset": 0,
    }

    mixed = client.get("/explorer", query_string={"pivot": PIVOT_ID, "via": "director"})
    assert mixed.status_code == 200
    assert "de 1915 à 1921 (6 ans d’amplitude)" in mixed.text
    assert "Plus anciens : <strong>1</strong>" in mixed.text
    assert "Même année (1916) : <strong>1</strong>" in mixed.text
    assert "Plus récents : <strong>1</strong>" in mixed.text
    assert "data-chronology-stage hidden" in mixed.text

    # Single neighbor on a different year.
    api.search.return_value = {"films": [pivot, newer], "total": 2, "limit": 100, "offset": 0}
    single = client.get("/explorer", query_string={"pivot": PIVOT_ID, "via": "director"})
    assert single.status_code == 200
    assert "de 1916 à 1921 (5 ans d’amplitude)" in single.text
    assert "Plus anciens : <strong>0</strong>" in single.text
    assert "Même année (1916) : <strong>0</strong>" in single.text
    assert "Plus récents : <strong>1</strong>" in single.text


def test_pivot_zero_neighbors_stays_coherent_without_chart_stage(accounts):
    client, api = accounts
    pivot = _movie(PIVOT_ID, "Charlot patine", 1916)
    api.atlas_pivot.return_value = pivot
    api.search.return_value = {"films": [pivot], "total": 1, "limit": 100, "offset": 0}

    response = client.get("/explorer", query_string={"pivot": PIVOT_ID, "via": "director"})
    assert response.status_code == 200
    assert "<summary>Situer les films dans le temps</summary>" in response.text
    assert (
        "Aucun autre film relié pour ce lien et ces filtres autour de Charlot patine (1916)."
        in response.text
    )
    assert "Aucun autre film pour ce lien et ces filtres." in response.text
    assert "data-chronology-stage" not in response.text


def test_pivot_duplicate_titles_and_special_characters_keep_distinct_keys(accounts):
    client, api = accounts
    pivot = _movie(PIVOT_ID, "La Rue <1>", 1920)
    twin_a = _movie(NEIGHBOR_A_ID, "La Rue <1>", 1918)
    twin_b = _movie(NEIGHBOR_B_ID, "La Rue <1>", 1924)
    api.atlas_pivot.return_value = pivot
    api.search.return_value = {
        "films": [twin_a, pivot, twin_b],
        "total": 3,
        "limit": 100,
        "offset": 0,
    }

    response = client.get("/explorer", query_string={"pivot": PIVOT_ID, "via": "director"})
    assert response.status_code == 200
    assert "<1>" not in response.text
    assert "La Rue &lt;1&gt;" in response.text
    assert f'data-chronology-key="neighbor:0:{NEIGHBOR_A_ID}"' in response.text
    assert f'data-chronology-key="neighbor:1:{NEIGHBOR_B_ID}"' in response.text
    assert 'id="atlas-neighbor-1"' in response.text
    assert 'id="atlas-neighbor-2"' in response.text


def test_template_handles_missing_years_without_inventing_dates(accounts):
    client, _ = accounts
    app = client.application

    def render_network(pivot, neighbors):
        with app.test_request_context(f"/explorer?pivot={pivot['id']}&via=director"):
            return render_template(
                "_atlas_network.html",
                pivot=pivot,
                neighbors=neighbors,
                choices={"director": ("Même réalisation", pivot["realisateur"], "director")},
                relationship=("Même réalisation", pivot["realisateur"], "director"),
                query={"pivot": pivot["id"], "via": "director"},
                metadata={film["id"]: {"country": None, "runtime": None} for film in neighbors},
                stock={film["id"]: 0 for film in neighbors},
                overview_complete=True,
            )

    pivot = _movie(PIVOT_ID, "Film repère", 1920)
    dated = _movie(NEIGHBOR_A_ID, "Film daté", 1925)
    undated = _movie(NEIGHBOR_B_ID, "Film sans date", None)

    partial = render_network(pivot, [dated, undated])
    assert (
        "1 film relié sans année renseignée (hors axe, présent dans la liste ci-dessous)."
        in partial
    )
    assert "Plus récents : <strong>1</strong>" in partial
    assert 'data-chronology-year=""' in partial
    assert "Année non renseignée · Charlie Chaplin" in partial
    assert "data-chronology-stage" in partial

    all_undated = render_network(pivot, [undated])
    assert (
        "Aucun film relié n’a d’année renseignée à comparer avec Film repère (1920)." in all_undated
    )
    assert "data-chronology-stage" not in all_undated

    undated_pivot = render_network(_movie(PIVOT_ID, "Repère sans date", None), [dated])
    assert (
        "L’année de sortie du film de départ (Repère sans date) n’est pas renseignée"
        in undated_pivot
    )
    assert "data-chronology-stage" not in undated_pivot


def test_chronology_assets_respect_gzip_budget_and_static_safety():
    vendor_d3 = (STATIC_DIR / "vendor" / "atlas-d3-7.9.2.min.js").read_bytes()
    script_bytes = (STATIC_DIR / "atlas-chronology.js").read_bytes()
    style_bytes = (STATIC_DIR / "atlas-chronology.css").read_bytes()

    assert (
        hashlib.sha256(vendor_d3).hexdigest()
        == "912111098ea99503a6f4967361d2bbdc9dbf58cf9c678c8e27e5b02d1a07f0c1"
    )
    assert (
        hashlib.sha256((STATIC_DIR / "vendor/D3-LICENSE.txt").read_bytes()).hexdigest()
        == "2a6d2d5f32ba0b755ddbc1c833f766e30cdbe6ebe9a6d4e3e24427721f0b63d3"
    )
    assert len(vendor_d3) == 280_622
    vendor_gz = len(gzip.compress(vendor_d3, mtime=0))
    script_gz = len(gzip.compress(script_bytes, mtime=0))
    style_gz = len(gzip.compress(style_bytes, mtime=0))
    assert vendor_gz == 92_535
    assert vendor_gz + script_gz + style_gz <= 100 * 1024

    source = script_bytes.decode("utf-8")
    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "eval(",
        "new Function",
        "forceSimulation",
        ".style(",
        ".style.",
        "http://",
        "https://",
        "mouseenter",
        "mouseover",
        "mousemove",
        "pointerenter",
    ):
        assert forbidden not in source, (
            f"Forbidden pattern found in atlas-chronology.js: {forbidden}"
        )
    assert "scaleLinear" in source
    assert ".data(" in source
    assert "getBBox" in source
    assert "M-5,-5 H5 V5 H-5 Z" in source
