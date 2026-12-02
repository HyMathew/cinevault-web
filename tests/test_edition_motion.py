"""Contract tests for the on-demand Vault edition-switch GSAP motion cue."""

import gzip
import hashlib
import re
from pathlib import Path

from test_accounts import accounts as accounts
from test_enterprise_catalogue import FILM

STATIC_DIR = Path(__file__).resolve().parents[1] / "app" / "static"
VENDOR_BUNDLE = STATIC_DIR / "vendor" / "edition-gsap-3.15.1.min.js"
MOTION_MODULE = STATIC_DIR / "edition-motion.js"


def _multi_edition_film():
    return {
        **FILM,
        "copy_count": 2,
        "copy_supports": ["blu-ray", "dvd"],
        "editions": [
            {
                "id": "ed-br",
                "label": "Restauration 4K",
                "support": "blu-ray",
                "publisher": "Atelier Nord",
                "publication_year": 2023,
                "ean": "3700000000011",
            },
            {
                "id": "ed-dvd",
                "label": "Édition Collector DVD",
                "support": "dvd",
                "publisher": "Archives Sud",
                "publication_year": 2008,
                "ean": "3700000000028",
            },
        ],
        "copies": [
            {
                "id": "copy-br",
                "movie_id": FILM["id"],
                "edition_id": "ed-br",
                "support": "blu-ray",
                "location": "Rayon A",
                "condition": "good",
                "_etag": '"copy-br-v1"',
            },
            {
                "id": "copy-dvd",
                "movie_id": FILM["id"],
                "edition_id": "ed-dvd",
                "support": "dvd",
                "location": "Rayon B",
                "condition": "good",
                "_etag": '"copy-dvd-v1"',
            },
        ],
    }


def test_multi_edition_inspector_exposes_jinja_lazy_motion_urls_and_strict_csp(accounts):
    client, api = accounts
    api.get.return_value = _multi_edition_film()

    page = client.get("/films/film-id")
    assert page.status_code == 200
    assert 'data-motion-vendor="/static/vendor/edition-gsap-3.15.1.min.js"' in page.text
    assert 'data-motion-module="/static/edition-motion.js"' in page.text
    assert 'class="edition-case-cue" data-edition-cue-case' in page.text
    assert not re.search(r"<script[^>]+edition-gsap-3\.15\.1\.min\.js", page.text)
    assert not re.search(r"<script[^>]+edition-motion\.js", page.text)

    csp = page.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp


def test_single_edition_omits_lazy_motion_attributes_and_no_js_content_stays_complete(accounts):
    client, api = accounts
    api.get.return_value = {
        **FILM,
        "editions": [
            {
                "id": "ed-only",
                "label": "Édition Unique",
                "support": "blu-ray",
                "publisher": "Maison A",
                "publication_year": 2022,
            }
        ],
    }

    page = client.get("/films/film-id")
    assert page.status_code == 200
    assert 'id="edition-case-dialog"' in page.text
    assert "data-motion-vendor=" not in page.text
    assert "data-motion-module=" not in page.text
    assert 'id="edition-ed-only"' in page.text
    assert "Édition Unique" in page.text
    assert "Maison A" in page.text


def test_on_demand_motion_assets_stay_under_80kib_gzip_with_intact_license_and_serve_js(accounts):
    client, _api = accounts
    vendor_bytes = VENDOR_BUNDLE.read_bytes()
    module_bytes = MOTION_MODULE.read_bytes()

    assert (
        hashlib.sha256(vendor_bytes).hexdigest()
        == "3d1bea374ab1b703cc5c4105358eec63c4465efdc573931dc116e34a0a190c1b"
    )
    header = vendor_bytes[:320].decode("utf-8")
    assert "GSAP 3.15.1" in header
    assert "https://gsap.com/standard-license" in header

    gzip_total = len(gzip.compress(vendor_bytes, mtime=0)) + len(
        gzip.compress(module_bytes, mtime=0)
    )
    assert gzip_total < 80 * 1024

    for asset_url in (
        "/static/vendor/edition-gsap-3.15.1.min.js",
        "/static/edition-motion.js",
    ):
        response = client.get(asset_url)
        try:
            assert response.status_code == 200
            assert "javascript" in response.mimetype
        finally:
            response.close()


def test_atlas_has_no_coupling_with_edition_motion(accounts):
    client, api = accounts
    api.search.return_value = {"films": [FILM], "total": 1, "limit": 100, "offset": 0}

    page = client.get("/explorer")
    assert page.status_code == 200
    assert "edition-gsap-3.15.1.min.js" not in page.text
    assert "edition-motion.js" not in page.text
    assert "edition-inspector.js" not in page.text
