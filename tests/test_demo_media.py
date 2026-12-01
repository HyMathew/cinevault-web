import hashlib
import json
from unittest.mock import Mock

import pytest

from app import create_app


def manifest_fixture(tmp_path):
    root = tmp_path / "media"
    root.mkdir()
    filename = "fixture-320.webp"
    content = b"RIFF" + bytes(4) + b"WEBP"
    (root / filename).write_bytes(content)
    credit = {
        "sourceUrl": "https://example.test/film",
        "license": "Public domain",
        "licenseUrl": "",
        "artist": "Archive",
    }
    picture = {
        "variants": [
            {
                "path": filename,
                "width": 320,
                "height": 180,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        ],
        "attribution": credit,
    }
    manifest = {
        "version": 1,
        "asset_root": str(root),
        "featured_id": "fixture",
        "films": {
            "fixture": {
                "title": "Le film",
                "director": "Artiste",
                "year": 1926,
                "runtime": 75,
                "poster": picture,
                "backdrop": picture,
            },
        },
    }
    return tmp_path / "manifest.json", manifest


def app_from(path, manifest, *, enterprise=True):
    path.write_text(json.dumps(manifest), encoding="utf-8")
    api = Mock()
    film = {
        "id": "fixture",
        "titre": "Le film",
        "realisateur": "Artiste",
        "annee": 1926,
        "genres": ["Drame"],
        "synopsis": "Un film de démonstration.",
        "copy_count": 1,
        "copy_supports": ["dvd"],
        "available_count": 1,
    }
    api.search.return_value = {"films": [film], "total": 1, "offset": 0, "limit": 18}
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "synthetic-unit-test-session-key-32-bytes-minimum",
            "ENTERPRISE_ENABLED": enterprise,
            "API_CLIENT": api,
            "CINEVAULT_DEMO_MEDIA": str(path),
        }
    )
    return app, api, film


def test_demo_media_bind_by_identity_and_only_serve_allowlisted_webp(tmp_path):
    path, manifest = manifest_fixture(tmp_path)
    app, api, film = app_from(path, manifest)
    client = app.test_client()
    page = client.get("/")
    assert page.status_code == 200
    assert b"/demo-media/fixture-320.webp" in page.data
    assert b"/static/demo-chroma.css" in page.data
    digest = manifest["films"]["fixture"]["poster"]["variants"][0]["sha256"]
    assert f'data-chroma="{digest}"'.encode() in page.data
    assert b"comptes de test" in page.data
    assert b"manifest.json" not in page.data
    with client.get("/demo-media/fixture-320.webp") as image:
        assert image.status_code == 200
        assert image.mimetype == "image/webp"
        assert image.headers["X-Content-Type-Options"] == "nosniff"
    assert client.get("/demo-media/unknown.webp").status_code == 404
    assert client.get("/recherche/films?q=film").json["films"][0]["poster_url"] == (
        "/demo-media/fixture-320.webp"
    )
    film["realisateur"] = "Autre réalisateur"
    assert b"/demo-media/fixture-320.webp" not in client.get("/").data
    assert "poster_url" not in client.get("/recherche/films?q=film").json["films"][0]
    api.me.assert_not_called()


def test_demo_configuration_is_ignored_in_academic_mode(tmp_path):
    path, manifest = manifest_fixture(tmp_path)
    app, _, _ = app_from(path, manifest, enterprise=False)
    assert "cinevault_demo_media" not in app.extensions
    assert app.test_client().get("/demo-media/fixture-320.webp").status_code == 404


@pytest.mark.parametrize("invalid", ("digest", "path", "source"))
def test_invalid_demo_manifest_stops_startup(tmp_path, invalid):
    path, manifest = manifest_fixture(tmp_path)
    media = manifest["films"]["fixture"]["poster"]
    if invalid == "digest":
        media["variants"][0]["sha256"] = "0" * 64
    elif invalid == "path":
        media["variants"][0]["path"] = "../fixture-320.webp"
    else:
        media["attribution"]["sourceUrl"] = "javascript:alert(1)"
    with pytest.raises(RuntimeError, match="Manifeste des médias"):
        app_from(path, manifest)
