"""Reproducible Playwright verification bench for the Atlas relational chronology panel.

Usage (from repository root with Flask and Playwright installed):
    python lab/antigravity/atlas-d3-chronology/verify.py
    python lab/antigravity/atlas-d3-chronology/verify.py --screenshots reports/atlas-chronology
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import threading
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PIVOT_CHAPLIN = "013ad74e-326e-4c3c-a5e4-c7079890da75"
NEIGHBOR_CHAPLIN = "142ab303-fea9-4e43-8aea-a900c73086db"
PIVOT_SPREAD = "023ad74e-326e-4c3c-a5e4-c7079890da75"
PIVOT_DENSE = "033ad74e-326e-4c3c-a5e4-c7079890da75"
PIVOT_EMPTY = "043ad74e-326e-4c3c-a5e4-c7079890da75"


def _film(film_id: str, titre: str, annee: int, realisateur: str, acteurs: list[str]) -> dict:
    return {
        "id": film_id,
        "titre": titre,
        "annee": annee,
        "realisateur": realisateur,
        "acteurs": acteurs,
        "synopsis": "Notice de démonstration locale.",
        "genres": ["Comédie"],
        "support": "blu-ray",
        "copy_count": 1,
        "copy_supports": ["blu-ray"],
        "available_count": 1,
        "copies": [],
        "_etag": '"v1"',
    }


def _build_corpus() -> tuple[dict[str, dict], dict[str, list[dict]]]:
    chaplin_pivot = _film(
        PIVOT_CHAPLIN,
        "Charlot patine",
        1916,
        "Charlie Chaplin",
        ["Eric Campbell", "Edna Purviance"],
    )
    chaplin_same = _film(
        NEIGHBOR_CHAPLIN,
        "Charlot chef de rayon",
        1916,
        "Charlie Chaplin",
        ["Eric Campbell", "Edna Purviance"],
    )

    spread_pivot = _film(PIVOT_SPREAD, "La Rue", 1924, "Ada Lumière", ["Max Linder"])
    spread_neighbors = [
        _film(
            "11111111-1111-4111-8111-111111111101", "Le Départ", 1914, "Ada Lumière", ["Max Linder"]
        ),
        _film(
            "11111111-1111-4111-8111-111111111102", "La Rue", 1919, "Ada Lumière", ["Max Linder"]
        ),
        _film(
            "11111111-1111-4111-8111-111111111103",
            "Entre-deux",
            1924,
            "Ada Lumière",
            ["Max Linder"],
        ),
        _film(
            "11111111-1111-4111-8111-111111111104", "La Rue", 1931, "Ada Lumière", ["Max Linder"]
        ),
        _film(
            "11111111-1111-4111-8111-111111111105", "Le Retour", 1938, "Ada Lumière", ["Max Linder"]
        ),
    ]

    dense_pivot = _film(PIVOT_DENSE, "Chronique centrale", 1925, "Collectif Atlas", ["Clara Test"])
    dense_neighbors = [
        _film(
            f"22222222-2222-4222-8222-{i:012d}",
            f"Film d’archive {i + 1}",
            1918 + (i % 14),
            "Collectif Atlas",
            ["Clara Test"],
        )
        for i in range(18)
    ]

    empty_pivot = _film(PIVOT_EMPTY, "Œuvre isolée", 1927, "Solo Cinéaste", ["Unique Interprète"])

    pivots = {
        PIVOT_CHAPLIN: chaplin_pivot,
        PIVOT_SPREAD: spread_pivot,
        PIVOT_DENSE: dense_pivot,
        PIVOT_EMPTY: empty_pivot,
    }
    by_actor = {
        "Eric Campbell": [chaplin_pivot, chaplin_same],
        "Max Linder": [spread_pivot, *spread_neighbors],
        "Clara Test": [dense_pivot, *dense_neighbors],
        "Unique Interprète": [empty_pivot],
    }
    return pivots, by_actor


def _start_server():
    from werkzeug.serving import make_server

    from app import create_app

    pivots, by_actor = _build_corpus()
    api = Mock()
    api.atlas_pivot.side_effect = lambda pid: pivots[pid]

    def fake_search(**kwargs):
        actor = kwargs.get("actor")
        if actor and actor in by_actor:
            films = by_actor[actor]
        else:
            films = list(pivots.values())
        return {"films": films, "total": len(films), "limit": 100, "offset": 0}

    api.search.side_effect = fake_search

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "synthetic-playwright-bench-key-32-bytes-min",
            "ENTERPRISE_ENABLED": True,
            "API_CLIENT": api,
        }
    )
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


def _measure_gzip_sizes() -> dict[str, int]:
    static_dir = ROOT / "app" / "static"
    files = {
        "vendor_d3": static_dir / "vendor" / "atlas-d3-7.9.2.min.js",
        "panel_js": static_dir / "atlas-chronology.js",
        "panel_css": static_dir / "atlas-chronology.css",
    }
    out = {}
    for name, path in files.items():
        raw = path.read_bytes()
        out[f"{name}_raw_bytes"] = len(raw)
        out[f"{name}_gzip_bytes"] = len(gzip.compress(raw, mtime=0))
    out["total_panel_gzip_bytes"] = (
        out["vendor_d3_gzip_bytes"] + out["panel_js_gzip_bytes"] + out["panel_css_gzip_bytes"]
    )
    return out


def run_verification(screenshot_dir: Path | None = None, engine: str = "chromium") -> dict:
    from playwright.sync_api import sync_playwright

    server, base_url = _start_server()
    results: dict = {"sizes": _measure_gzip_sizes(), "checks": {}}
    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    try:
        with sync_playwright() as p:
            browser = getattr(p, engine).launch()
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            console_errors: list[str] = []
            page.on("pageerror", lambda err: console_errors.append(str(err)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )

            # 1. Zero D3 / chronology assets on home and non-pivot explorer
            for route in ("/", "/explorer"):
                requests_seen: list[str] = []

                def log_request(request):
                    requests_seen.append(request.url)

                page.on("request", log_request)
                page.goto(f"{base_url}{route}", wait_until="networkidle")
                page.remove_listener("request", log_request)
                d3_hits = [r for r in requests_seen if "atlas-d3" in r or "atlas-chronology" in r]
                assert not d3_hits, f"Unexpected chronology requests on {route}: {d3_hits}"
            results["checks"]["zero_load_home_and_frise"] = True

            # 2. Chaplin same-year pivot: zero D3 before click, exactly 1 D3 fetch after click
            chaplin_url = f"{base_url}/explorer?pivot={PIVOT_CHAPLIN}&via=actor:Eric+Campbell"
            d3_requests: list[str] = []
            page.on(
                "request",
                lambda req: d3_requests.append(req.url) if "atlas-d3" in req.url else None,
            )
            page.goto(chaplin_url, wait_until="networkidle")
            assert len(d3_requests) == 0, f"D3 loaded before toggle: {d3_requests}"
            if screenshot_dir:
                page.locator("#liens-de-film").screenshot(
                    path=str(screenshot_dir / "before-chaplin-1440.png")
                )

            summary = page.locator("[data-atlas-chronology] > summary")
            summary.click()
            page.locator(
                "[data-atlas-chronology][data-chronology-state='ready'] svg.atlas-chrono-svg"
            ).wait_for()
            assert len(d3_requests) == 1, (
                f"Expected 1 D3 request after open, got {len(d3_requests)}"
            )

            # Re-closing and reopening must not re-fetch D3
            summary.click()
            summary.click()
            page.wait_for_timeout(150)
            assert len(d3_requests) == 1, f"D3 re-fetched on reopen: {len(d3_requests)}"

            ticks = page.locator(
                "svg.atlas-chrono-svg .atlas-chrono-tick-label"
            ).all_text_contents()
            assert ticks == ["1915", "1916", "1917"], f"Unexpected same-year ticks: {ticks}"
            if screenshot_dir:
                page.locator("#liens-de-film").screenshot(
                    path=str(screenshot_dir / "after-chaplin-1440.png")
                )
            results["checks"]["chaplin_same_year_lazy_load"] = {
                "ticks": ticks,
                "d3_requests": len(d3_requests),
            }

            # 3. Viewports 320 / 390 / 1440 with spread & dense corpus (no horizontal overflow + subset note)
            viewport_report = {}
            for width, height in ((320, 700), (390, 844), (1440, 900)):
                page.set_viewport_size({"width": width, "height": height})
                page.goto(
                    f"{base_url}/explorer?pivot={PIVOT_DENSE}&via=actor:Clara+Test",
                    wait_until="networkidle",
                )
                page.locator("[data-atlas-chronology] > summary").click()
                page.locator(
                    "[data-atlas-chronology][data-chronology-state='ready'] svg.atlas-chrono-svg"
                ).wait_for()
                overflow = page.evaluate(
                    "document.documentElement.scrollWidth > document.documentElement.clientWidth"
                )
                assert not overflow, f"Horizontal overflow detected at {width}x{height}"
                caption_text = page.locator("[data-chronology-caption]").inner_text()
                assert "Libellés affichés sur le graphique" in caption_text, caption_text
                node_count = page.locator("svg.atlas-chrono-svg .atlas-chrono-node").count()
                assert node_count == 19, (
                    f"Expected 19 plotted points (1 pivot + 18 neighbors), got {node_count}"
                )
                viewport_report[f"{width}x{height}"] = {
                    "overflow": overflow,
                    "nodes": node_count,
                    "caption": caption_text,
                }
                if screenshot_dir:
                    page.locator("#liens-de-film").screenshot(
                        path=str(screenshot_dir / f"after-dense-{width}.png")
                    )
            results["checks"]["viewports"] = viewport_report

            # 4. Real keyboard navigation (Tab -> Enter -> Tab -> ArrowRight -> Enter jumps to list link)
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(
                f"{base_url}/explorer?pivot={PIVOT_SPREAD}&via=actor:Max+Linder",
                wait_until="networkidle",
            )
            summary = page.locator("[data-atlas-chronology] > summary")
            for _ in range(90):
                page.keyboard.press("Tab")
                if summary.evaluate("(element) => element === document.activeElement"):
                    break
            else:
                raise AssertionError("The chronology summary is not reachable with Tab")
            page.keyboard.press("Enter")
            page.locator(
                "[data-atlas-chronology][data-chronology-state='ready'] svg.atlas-chrono-svg"
            ).wait_for()
            page.keyboard.press("Tab")
            focused_role = page.evaluate("document.activeElement?.getAttribute('data-node-key')")
            assert focused_role, "Tab did not enter SVG timeline"
            page.keyboard.press("ArrowRight")
            readout_text = page.locator("[data-chronology-readout]").inner_text()
            assert (
                "La Rue" in readout_text
                or "Le Retour" in readout_text
                or "Entre-deux" in readout_text
            )
            page.keyboard.press("Enter")
            landed_in_list = page.evaluate(
                "Boolean(document.activeElement?.closest('.atlas-neighbors'))"
            )
            assert landed_in_list, "Enter on neighbor dot did not focus the matching list card link"
            results["checks"]["keyboard_navigation"] = {
                "readout": readout_text,
                "landed_in_list": landed_in_list,
            }

            # 5. Empty neighbor case stays coherent without D3 load
            empty_d3 = []
            page.on(
                "request", lambda req: empty_d3.append(req.url) if "atlas-d3" in req.url else None
            )
            page.goto(
                f"{base_url}/explorer?pivot={PIVOT_EMPTY}&via=actor:Unique+Interpr%C3%A8te",
                wait_until="networkidle",
            )
            page.locator("[data-atlas-chronology] > summary").click()
            page.wait_for_timeout(150)
            assert not empty_d3, f"D3 should not load when there are 0 neighbors: {empty_d3}"
            results["checks"]["empty_neighbors_no_d3"] = True

            # 6. Reduced motion & D3 failure fallback in a fresh context
            fallback_ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                reduced_motion="reduce",
            )
            fallback_page = fallback_ctx.new_page()
            fallback_page.route("**/atlas-d3-7.9.2.min.js", lambda route: route.abort())
            fallback_page.goto(chaplin_url, wait_until="networkidle")
            fallback_page.locator("[data-atlas-chronology] > summary").click()
            fallback_page.locator(
                "[data-atlas-chronology][data-chronology-state='fallback']"
            ).wait_for()
            fallback_text = fallback_page.locator("[data-chronology-fallback]").inner_text()
            assert "n’a pas pu être chargée" in fallback_text
            assert fallback_page.locator(".atlas-neighbors a").count() >= 2
            results["checks"]["d3_unavailable_fallback_and_reduced_motion"] = fallback_text
            fallback_ctx.close()

            assert not console_errors, f"Console/page errors detected: {console_errors}"
            results["checks"]["console_errors"] = 0
            browser.close()
    finally:
        server.shutdown()

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path, default=None)
    parser.add_argument("--browser", choices=("chromium", "firefox"), default="chromium")
    args = parser.parse_args()
    report = run_verification(args.screenshots, args.browser)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
