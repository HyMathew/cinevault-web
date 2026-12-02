import gzip

import pytest

from app import create_app


@pytest.mark.parametrize(
    "resource",
    [
        "/static/overdrive.css",
        "/static/atlas-chronology.css",
        "/static/atlas-chronology.js",
        "/static/vendor/atlas-d3-7.9.2.min.js",
        "/static/edition-motion.js",
        "/static/vendor/edition-gsap-3.15.1.min.js",
    ],
)
def test_only_static_frontend_assets_negotiate_gzip(resource):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "synthetic-unit-test-session-key-32-bytes-minimum",
            "ENTERPRISE_ENABLED": True,
        }
    )
    client = app.test_client()
    with (
        client.get(resource, headers={"Accept-Encoding": "gzip"}) as compressed,
        client.get(resource, headers={"Accept-Encoding": "gzip;q=0.3, identity;q=1"}) as identity,
    ):
        assert compressed.headers["Content-Encoding"] == "gzip"
        assert "Content-Encoding" not in identity.headers
        assert compressed.headers["Vary"] == identity.headers["Vary"] == "Accept-Encoding"
        assert gzip.decompress(compressed.data) == identity.data
        assert compressed.headers["ETag"] != identity.headers["ETag"]
        etag, prefix = compressed.headers["ETag"], identity.data[:10]
    cached = client.get(
        resource,
        headers={
            "Accept-Encoding": "gzip",
            "If-None-Match": etag,
        },
    )
    assert cached.status_code == 304 and cached.headers["Vary"] == "Accept-Encoding"
    with client.get(resource, headers={"Accept-Encoding": "gzip", "Range": "bytes=0-9"}) as part:
        assert part.status_code == 206 and part.data == prefix
        assert "Content-Encoding" not in part.headers

    login = client.get("/connexion", headers={"Accept-Encoding": "gzip"})
    assert login.status_code == 200 and "Content-Encoding" not in login.headers
