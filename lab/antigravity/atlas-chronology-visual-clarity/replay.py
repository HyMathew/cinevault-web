"""Playwright qualification bench for the Atlas relational chronology on the real local pair.

Usage:
    python lab/antigravity/atlas-chronology-visual-clarity/replay.py \
        --url http://127.0.0.1:5000 \
        --fixture path/to/fixture.json \
        --output reports/atlas-chronology-visual-clarity \
        --browser chromium
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[3]
VIEWPORTS: tuple[tuple[int, int], ...] = ((320, 700), (390, 844), (1440, 900))


def parse_origin(raw_url: str) -> str:
    parsed = urlsplit(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid --url origin: {raw_url!r}")
    return f"{parsed.scheme}://{parsed.netloc}"


def load_fixture(fixture_path: Path) -> dict[str, Any]:
    data = json.loads(fixture_path.read_text(encoding="utf-8"))
    v5 = data.get("v5")
    if not isinstance(v5, dict):
        raise ValueError("Fixture JSON must contain a top-level 'v5' object.")

    pivot = v5.get("pivot") or {}
    pivot_url = str(pivot.get("url") or "").strip()
    pivot_path = urlsplit(pivot_url).path.rstrip("/")
    pivot_id = pivot_path.rsplit("/", 1)[-1] if pivot_path else ""
    if not pivot_id:
        raise ValueError(f"Could not extract pivot ID from v5.pivot.url={pivot_url!r}")

    actor = str(v5.get("actor") or "").strip()
    if not actor:
        raise ValueError("Fixture JSON must define non-empty v5.actor.")

    target = v5.get("target") or {}
    target_title = str(target.get("title") or "").strip()
    if not target_title:
        raise ValueError("Fixture JSON must define non-empty v5.target.title.")

    return {
        "pivot_id": pivot_id,
        "pivot_url": pivot_url,
        "pivot_title": str(pivot.get("title") or "").strip() or None,
        "actor": actor,
        "target_title": target_title,
        "target_url": str(target.get("url") or "").strip() or None,
    }


def build_explorer_url(origin: str, pivot_id: str, actor: str) -> str:
    query = urlencode({"pivot": pivot_id, "via": f"actor:{actor}"}, safe=":")
    return f"{origin}/explorer?{query}"


def measure_local_assets() -> dict[str, int] | None:
    static_dir = ROOT / "app" / "static"
    paths = {
        "vendor_d3": static_dir / "vendor" / "atlas-d3-7.9.2.min.js",
        "panel_js": static_dir / "atlas-chronology.js",
        "panel_css": static_dir / "atlas-chronology.css",
    }
    if not all(p.is_file() for p in paths.values()):
        return None
    out: dict[str, int] = {}
    for name, path in paths.items():
        raw = path.read_bytes()
        raw_lf = raw.replace(b"\r\n", b"\n")
        out[f"{name}_raw_bytes"] = len(raw)
        out[f"{name}_gzip_bytes"] = len(gzip.compress(raw, mtime=0))
        out[f"{name}_lf_gzip_bytes"] = len(gzip.compress(raw_lf, mtime=0))
    out["total_gzip_bytes"] = (
        out["vendor_d3_gzip_bytes"] + out["panel_js_gzip_bytes"] + out["panel_css_gzip_bytes"]
    )
    out["total_lf_gzip_bytes"] = (
        out["vendor_d3_lf_gzip_bytes"]
        + out["panel_js_lf_gzip_bytes"]
        + out["panel_css_lf_gzip_bytes"]
    )
    return out


class RequestGuard:
    """Monitors every browser request for cross-origin traffic, mutations, and D3 loading."""

    def __init__(self, origin: str) -> None:
        self.origin = origin
        self.cross_origin: list[str] = []
        self.mutations: list[dict[str, str]] = []
        self.d3_requests: list[str] = []
        self.chrono_requests: list[str] = []
        self.total_requests = 0

    def attach(self, page: Any) -> None:
        page.on("request", self._on_request)

    def _on_request(self, request: Any) -> None:
        self.total_requests += 1
        url = request.url
        method = request.method.upper()
        parsed = urlsplit(url)
        if parsed.scheme in ("http", "https"):
            req_origin = f"{parsed.scheme}://{parsed.netloc}"
            if req_origin != self.origin:
                self.cross_origin.append(f"{method} {url}")
        if method not in ("GET", "HEAD"):
            self.mutations.append({"method": method, "url": url})
        if "atlas-d3-7.9.2.min.js" in url:
            self.d3_requests.append(url)
        if "atlas-d3" in url or "atlas-chronology" in url:
            self.chrono_requests.append(url)


def snapshot_neighbor_list(page: Any) -> list[dict[str, Any]]:
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#liens-de-film .atlas-neighbors > li')).map(li => {
            const titleLink = li.querySelector('h4 a[href]');
            const repivotLink = li.querySelector('a.atlas-repivot[href]');
            return {
                id: li.id || '',
                key: li.dataset.chronologyKey || '',
                title: (li.dataset.chronologyTitle || '').trim(),
                year: (li.dataset.chronologyYear || '').trim(),
                detailHref: titleLink ? titleLink.getAttribute('href') : '',
                repivotHref: repivotLink ? repivotLink.getAttribute('href') : '',
            };
        })"""
    )


def inspect_chronology_geometry(page: Any) -> dict[str, Any]:
    """Reads DOM years and rendered SVG bounding boxes directly from the live browser."""
    return page.evaluate(
        """() => {
            const section = document.querySelector('#liens-de-film');
            const details = section.querySelector('[data-atlas-chronology]');
            const stage = details.querySelector('[data-chronology-stage]');
            const readout = details.querySelector('[data-chronology-readout]');
            const caption = details.querySelector('[data-chronology-caption]');
            const svg = stage.querySelector('svg.atlas-chrono-svg');
            const toRect = el => {
                const r = el.getBoundingClientRect();
                return { x: r.x, y: r.y, left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height };
            };
            const parseTransform = el => {
                const m = /translate\\(([^,\\s]+)[,\\s]+([^)]+)\\)/.exec(el.getAttribute('transform') || '');
                return m ? { x: Number(m[1]), y: Number(m[2]) } : null;
            };
            const parseYear = raw => (/^\\d{4}$/.test(String(raw || '').trim()) ? Number.parseInt(raw, 10) : null);

            const pivotEl = section.querySelector('[data-chronology-role="pivot"]');
            const domPivot = {
                key: pivotEl?.dataset.chronologyKey || '',
                title: (pivotEl?.dataset.chronologyTitle || '').trim(),
                year: parseYear(pivotEl?.dataset.chronologyYear),
            };
            const domNeighbors = Array.from(section.querySelectorAll('[data-chronology-role="neighbor"]')).map(el => ({
                key: el.dataset.chronologyKey || '',
                title: (el.dataset.chronologyTitle || '').trim(),
                year: parseYear(el.dataset.chronologyYear),
            }));

            const svgRect = toRect(svg);
            const stageRect = toRect(stage);
            const readoutRect = toRect(readout);
            const captionRect = toRect(caption);

            const ticks = Array.from(svg.querySelectorAll('g.atlas-chrono-tick')).map(g => {
                const textEl = g.querySelector('text.atlas-chrono-tick-label');
                return {
                    year: Number.parseInt(g.dataset.tickYear || textEl?.textContent || '', 10),
                    text: (textEl?.textContent || '').trim(),
                    isPivot: g.classList.contains('is-pivot-year'),
                    pos: parseTransform(g),
                    rect: toRect(textEl),
                };
            });

            const ruleEl = svg.querySelector('line.atlas-chrono-pivot-rule');
            const pivotRule = ruleEl ? {
                x1: Number(ruleEl.getAttribute('x1')),
                y1: Number(ruleEl.getAttribute('y1')),
                y2: Number(ruleEl.getAttribute('y2')),
                rect: toRect(ruleEl),
            } : null;

            const gaps = Array.from(svg.querySelectorAll('line.atlas-chrono-gap')).map(line => ({
                key: line.dataset.nodeKey || '',
                x1: Number(line.getAttribute('x1')),
                x2: Number(line.getAttribute('x2')),
                y: Number(line.getAttribute('y1')),
                active: line.classList.contains('is-active'),
                rect: toRect(line),
            }));

            const nodes = Array.from(svg.querySelectorAll('g.atlas-chrono-node')).map(g => {
                const mark = g.querySelector('path.atlas-chrono-mark');
                return {
                    key: g.dataset.nodeKey || '',
                    year: parseYear(g.dataset.nodeYear),
                    role: g.dataset.nodeRole || '',
                    active: g.classList.contains('is-active'),
                    tabindex: g.getAttribute('tabindex'),
                    ariaLabel: g.getAttribute('aria-label') || '',
                    pos: parseTransform(g),
                    markRect: mark ? toRect(mark) : toRect(g),
                };
            });

            const labels = Array.from(svg.querySelectorAll('text.atlas-chrono-label')).map(t => ({
                key: t.dataset.labelKey || '',
                text: (t.textContent || '').trim(),
                rect: toRect(t),
            }));

            return {
                overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
                scrollWidth: document.documentElement.scrollWidth,
                clientWidth: document.documentElement.clientWidth,
                state: details.dataset.chronologyState || '',
                svgWidth: Number(svg.getAttribute('width')),
                svgHeight: Number(svg.getAttribute('height')),
                svgRect,
                stageRect,
                readout: {
                    hidden: readout.hidden,
                    text: (readout.textContent || '').trim(),
                    activeKey: readout.dataset.activeKey || '',
                    activeCategory: readout.dataset.activeCategory || '',
                    rect: readoutRect,
                },
                caption: {
                    hidden: caption.hidden,
                    text: (caption.textContent || '').trim(),
                    rect: captionRect,
                },
                domPivot,
                domNeighbors,
                ticks,
                pivotRule,
                gaps,
                nodes,
                labels,
            };
        }"""
    )


def rects_overlap(a: dict[str, float], b: dict[str, float], pad: float = 0.0) -> bool:
    return not (
        a["right"] + pad <= b["left"]
        or b["right"] + pad <= a["left"]
        or a["bottom"] + pad <= b["top"]
        or b["bottom"] + pad <= a["top"]
    )


def validate_geometry(geo: dict[str, Any], width: int) -> dict[str, Any]:
    errors: list[str] = []
    if geo["overflow"]:
        errors.append(
            f"Horizontal overflow at {width}px: scrollWidth={geo['scrollWidth']} > clientWidth={geo['clientWidth']}"
        )

    dom_pivot = geo["domPivot"]
    dom_dated = [n for n in geo["domNeighbors"] if n["year"] is not None]
    dom_undated = [n for n in geo["domNeighbors"] if n["year"] is None]
    expected_by_key = {dom_pivot["key"]: dom_pivot["year"]}
    for item in dom_dated:
        expected_by_key[item["key"]] = item["year"]

    nodes = geo["nodes"]
    plotted_by_key = {n["key"]: n for n in nodes}
    if set(plotted_by_key) != set(expected_by_key):
        errors.append(
            f"DOM/SVG key mismatch: expected {len(expected_by_key)} dated items, plotted {len(plotted_by_key)}"
        )
    for key, year in expected_by_key.items():
        node = plotted_by_key.get(key)
        if node and node["year"] != year:
            errors.append(f"Year mismatch for {key}: DOM={year} vs SVG={node['year']}")
    for item in dom_undated:
        if item["key"] in plotted_by_key:
            errors.append(f"Undated film plotted on axis: {item['key']}")

    # Monotonicity and linear proportionality of SVG x coordinates vs DOM years
    distinct_years = sorted({n["year"] for n in nodes if n["year"] is not None})
    for i, a in enumerate(nodes):
        for b in nodes[i + 1 :]:
            if a["year"] == b["year"]:
                if abs(a["pos"]["x"] - b["pos"]["x"]) > 0.5:
                    errors.append(
                        f"Same-year vertical misalignment: {a['key']}@{a['pos']['x']} vs {b['key']}@{b['pos']['x']}"
                    )
            elif a["year"] < b["year"] and a["pos"]["x"] >= b["pos"]["x"]:
                errors.append(
                    f"Non-monotonic x: {a['year']}@{a['pos']['x']} vs {b['year']}@{b['pos']['x']}"
                )
            elif a["year"] > b["year"] and a["pos"]["x"] <= b["pos"]["x"]:
                errors.append(
                    f"Non-monotonic x: {a['year']}@{a['pos']['x']} vs {b['year']}@{b['pos']['x']}"
                )

    max_linear_error = 0.0
    if len(distinct_years) >= 2:
        min_y, max_y = distinct_years[0], distinct_years[-1]
        x_min = next(n["pos"]["x"] for n in nodes if n["year"] == min_y)
        x_max = next(n["pos"]["x"] for n in nodes if n["year"] == max_y)
        for n in nodes:
            expected_x = x_min + ((n["year"] - min_y) / (max_y - min_y)) * (x_max - x_min)
            err = abs(n["pos"]["x"] - expected_x)
            max_linear_error = max(max_linear_error, err)
        if max_linear_error > 1.0:
            errors.append(
                f"D3 linear scale proportionality error: {max_linear_error:.2f}px > 1.0px"
            )

    # Marker spacing on shared horizontal lanes
    for i, a in enumerate(nodes):
        for b in nodes[i + 1 :]:
            if abs(a["pos"]["y"] - b["pos"]["y"]) < 12 and abs(a["pos"]["x"] - b["pos"]["x"]) < 18:
                errors.append(
                    f"Crowded markers on same lane: {a['key']}({a['pos']}) & {b['key']}({b['pos']})"
                )

    # Axis ticks: pivot year + at least one other explicit year, zero tick overlap
    ticks = geo["ticks"]
    if not any(t["year"] == dom_pivot["year"] and t["isPivot"] for t in ticks):
        errors.append(
            f"Pivot year {dom_pivot['year']} missing or not highlighted in ticks: {ticks}"
        )
    if not any(t["year"] != dom_pivot["year"] for t in ticks):
        errors.append(f"No explicit non-pivot year in ticks: {ticks}")
    for i in range(1, len(ticks)):
        prev_r = ticks[i - 1]["rect"]
        curr_r = ticks[i]["rect"]
        if prev_r["right"] + 2 > curr_r["left"]:
            errors.append(
                f"Overlapping axis ticks: {ticks[i - 1]['text']} ({prev_r['right']:.1f}) vs {ticks[i]['text']} ({curr_r['left']:.1f})"
            )

    # Visible SVG labels: zero clipping, zero label-label / label-line / label-marker overlaps
    svg_rect = geo["svgRect"]
    labels = geo["labels"]
    rule_rect = geo["pivotRule"]["rect"] if geo["pivotRule"] else None
    for i, label in enumerate(labels):
        lr = label["rect"]
        if lr["width"] <= 0 or lr["height"] <= 0:
            continue
        if lr["left"] < svg_rect["left"] - 1 or lr["right"] > svg_rect["right"] + 1:
            errors.append(f"Clipped label '{label['text']}' at {width}px")
        for other in labels[i + 1 :]:
            if other["rect"]["width"] > 0 and rects_overlap(lr, other["rect"], pad=1.0):
                errors.append(f"Overlapping labels: '{label['text']}' vs '{other['text']}'")
        if label["key"] != dom_pivot["key"]:
            if rule_rect and rects_overlap(lr, rule_rect, pad=1.0):
                errors.append(f"Label '{label['text']}' crosses vertical pivot rule")
            for gap in geo["gaps"]:
                if abs(gap["x2"] - gap["x1"]) <= 1:
                    continue
                if rects_overlap(lr, gap["rect"], pad=1.0):
                    errors.append(f"Label '{label['text']}' crosses gap line of {gap['key']}")
            for node in nodes:
                if rects_overlap(lr, node["markRect"], pad=1.0):
                    errors.append(f"Label '{label['text']}' overlaps marker {node['key']}")

    # Independent active readout zone and explicit caption
    readout = geo["readout"]
    caption = geo["caption"]
    if readout["hidden"] or not readout["text"]:
        errors.append("Active readout is hidden or empty.")
    if readout["rect"]["top"] < geo["stageRect"]["bottom"] - 1:
        errors.append(
            "Active readout overlaps the chart stage instead of sitting in an independent zone."
        )
    if caption["hidden"] or not caption["text"]:
        errors.append("Chronology caption/legend is hidden or empty.")

    visible_neighbor_labels = [
        label["text"] for label in labels if label["key"] != dom_pivot["key"]
    ]
    if (
        len(visible_neighbor_labels) < len(dom_dated)
        and "Libellés affichés sur le graphique" not in caption["text"]
    ):
        errors.append(f"Subset disclosure missing from caption: {caption['text']!r}")

    return {
        "viewport": width,
        "svg_size": f"{geo['svgWidth']}x{geo['svgHeight']}",
        "overflow": geo["overflow"],
        "dom_pivot_year": dom_pivot["year"],
        "dom_dated_neighbors": len(dom_dated),
        "dom_undated_neighbors": len(dom_undated),
        "plotted_nodes": len(nodes),
        "max_linear_error_px": round(max_linear_error, 3),
        "ticks": [f"{t['text']}{'*' if t['isPivot'] else ''}" for t in ticks],
        "visible_labels": [label["text"] for label in labels],
        "visible_neighbor_label_count": len(visible_neighbor_labels),
        "readout_text": readout["text"],
        "caption_text": caption["text"],
        "errors": errors,
    }


def run_replay(
    origin: str, fixture: dict[str, Any], output_dir: Path, browser_name: str
) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    output_dir.mkdir(parents=True, exist_ok=True)
    target_url = build_explorer_url(origin, fixture["pivot_id"], fixture["actor"])
    guard = RequestGuard(origin)
    console_errors: list[str] = []

    report: dict[str, Any] = {
        "origin": origin,
        "browser": browser_name,
        "fixture": fixture,
        "explorer_url": target_url,
        "local_assets": measure_local_assets(),
        "checks": {},
    }

    with sync_playwright() as p:
        browser = getattr(p, browser_name).launch()
        try:
            # 1. Zero chronology/D3 assets on / and /explorer without pivot
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            guard.attach(page)
            page.on("pageerror", lambda err: console_errors.append(f"pageerror: {err}"))
            page.on(
                "console",
                lambda msg: (
                    console_errors.append(f"console.error: {msg.text}")
                    if msg.type == "error"
                    else None
                ),
            )

            non_pivot_counts: dict[str, Any] = {}
            for route in ("/", "/explorer"):
                before = len(guard.chrono_requests)
                resp = page.goto(f"{origin}{route}", wait_until="networkidle")
                assert resp is not None and resp.status == 200, (
                    f"GET {route} returned {resp.status if resp else None}"
                )
                assert len(guard.chrono_requests) == before, (
                    f"Chronology assets loaded on {route}: {guard.chrono_requests[before:]}"
                )
                if route == "/explorer":
                    non_pivot_counts["explorer_title"] = page.title()
            report["checks"]["zero_load_home_and_explorer"] = {"ok": True, **non_pivot_counts}

            # 2. Real pair: verify exact relation, list preservation, and lazy single D3 load
            d3_before_open = len(guard.d3_requests)
            resp = page.goto(target_url, wait_until="networkidle")
            assert resp is not None and resp.status == 200, (
                f"GET {target_url} returned {resp.status if resp else None}"
            )
            assert len(guard.d3_requests) == d3_before_open, (
                f"D3 loaded before opening panel: {guard.d3_requests}"
            )

            branch_title = page.locator("#liens-de-film .atlas-branch-title").inner_text().strip()
            selected_via = page.locator("#atlas-via").input_value()
            assert "Interprète en commun" in branch_title and fixture["actor"] in branch_title, (
                f"Unexpected relation heading: {branch_title!r} (expected actor {fixture['actor']!r})"
            )
            assert selected_via == f"actor:{fixture['actor']}", (
                f"Unexpected selected #atlas-via value: {selected_via!r}"
            )

            pivot_title_dom = (
                page.locator('[data-chronology-role="pivot"]').get_attribute(
                    "data-chronology-title"
                )
                or ""
            )
            if fixture["pivot_title"]:
                assert pivot_title_dom.strip() == fixture["pivot_title"], (
                    f"Pivot title mismatch: DOM={pivot_title_dom!r} vs fixture={fixture['pivot_title']!r}"
                )

            list_before = snapshot_neighbor_list(page)
            assert any(item["title"] == fixture["target_title"] for item in list_before), (
                f"Target title {fixture['target_title']!r} not found in .atlas-neighbors: {[i['title'] for i in list_before]}"
            )

            summary = page.locator("[data-atlas-chronology] > summary")
            summary.click()
            page.locator(
                "[data-atlas-chronology][data-chronology-state='ready'] svg.atlas-chrono-svg"
            ).wait_for()
            assert len(guard.d3_requests) == d3_before_open + 1, (
                f"Expected exactly 1 D3 request after opening, got {len(guard.d3_requests) - d3_before_open}"
            )

            # Re-closing and reopening must not re-fetch D3
            summary.click()
            summary.click()
            page.wait_for_timeout(150)
            assert len(guard.d3_requests) == d3_before_open + 1, "D3 was re-fetched on reopen"

            list_after = snapshot_neighbor_list(page)
            assert list_after == list_before, (
                "The real HTML neighbor list changed after opening chronology"
            )
            report["checks"]["real_pair_relation_and_list"] = {
                "pivot_title": pivot_title_dom,
                "branch_title": branch_title,
                "selected_via": selected_via,
                "neighbor_count": len(list_after),
                "target_found": fixture["target_title"],
                "list_preserved": True,
                "d3_requests": len(guard.d3_requests) - d3_before_open,
            }

            # 3. Viewports 320 / 390 / 1440: DOM-vs-D3 geometry + visible labels + screenshots
            viewport_reports: dict[str, Any] = {}
            for vp_w, vp_h in VIEWPORTS:
                page.set_viewport_size({"width": vp_w, "height": vp_h})
                page.goto(target_url, wait_until="networkidle")
                page.locator("[data-atlas-chronology] > summary").click()
                page.locator(
                    "[data-atlas-chronology][data-chronology-state='ready'] svg.atlas-chrono-svg"
                ).wait_for()
                page.wait_for_timeout(100)

                geo = inspect_chronology_geometry(page)
                summary_vp = validate_geometry(geo, vp_w)
                assert not summary_vp["errors"], (
                    f"Geometry/clarity errors at {vp_w}px: {summary_vp['errors']}"
                )

                chrono_png = output_dir / f"chronology-{browser_name}-{vp_w}.png"
                section_png = output_dir / f"section-{browser_name}-{vp_w}.png"
                page.locator("[data-atlas-chronology]").screenshot(path=str(chrono_png))
                page.locator("#liens-de-film").screenshot(path=str(section_png))
                summary_vp["screenshots"] = [chrono_png.name, section_png.name]
                viewport_reports[f"{vp_w}x{vp_h}"] = summary_vp
            report["checks"]["viewports"] = viewport_reports

            # 4. Real keyboard Tab -> Enter -> Tab -> Arrows, hover non-displacement, and Enter activation
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(target_url, wait_until="networkidle")
            summary = page.locator("[data-atlas-chronology] > summary")
            for _ in range(120):
                page.keyboard.press("Tab")
                if summary.evaluate("el => el === document.activeElement"):
                    break
            else:
                raise AssertionError("Chronology <summary> was not reachable with Tab")

            page.keyboard.press("Enter")
            page.locator(
                "[data-atlas-chronology][data-chronology-state='ready'] svg.atlas-chrono-svg"
            ).wait_for()
            page.keyboard.press("Tab")
            initial_key = page.evaluate("document.activeElement?.getAttribute('data-node-key')")
            assert initial_key, "Tab did not enter the SVG timeline nodes"

            # Navigate using real keyboard keys to select target_title ("Charlot à la plage")
            page.keyboard.press("Home")
            node_total = page.locator("svg.atlas-chrono-svg .atlas-chrono-node").count()
            selected_target = False
            readout_at_target = ""
            selected_key = ""
            for step in range(node_total):
                if step > 0:
                    page.keyboard.press("ArrowRight")
                current_readout = page.locator("[data-chronology-readout]").inner_text().strip()
                current_key = (
                    page.evaluate("document.activeElement?.getAttribute('data-node-key')") or ""
                )
                if fixture["target_title"] in current_readout and current_key.startswith(
                    "neighbor:"
                ):
                    selected_target = True
                    readout_at_target = current_readout
                    selected_key = current_key
                    break
            assert selected_target, (
                f"Could not reach {fixture['target_title']!r} via keyboard arrows"
            )

            # Hovering another node must NEVER displace keyboard selection or active readout
            other_node = page.locator(
                f"svg.atlas-chrono-svg .atlas-chrono-node:not([data-node-key='{selected_key}'])"
            ).first
            other_node.hover()
            page.wait_for_timeout(100)
            readout_after_hover = page.locator("[data-chronology-readout]").inner_text().strip()
            active_key_after_hover = page.locator(
                "svg.atlas-chrono-svg .atlas-chrono-node.is-active"
            ).get_attribute("data-node-key")
            focused_key_after_hover = page.evaluate(
                "document.activeElement?.getAttribute('data-node-key')"
            )
            assert readout_after_hover == readout_at_target, (
                f"Hover displaced active readout: {readout_at_target!r} -> {readout_after_hover!r}"
            )
            assert active_key_after_hover == selected_key, (
                f"Hover displaced active SVG node: {selected_key!r} -> {active_key_after_hover!r}"
            )
            assert focused_key_after_hover == selected_key, (
                f"Hover moved focus away from {selected_key!r} to {focused_key_after_hover!r}"
            )

            # Activate selected node via Enter and verify landing on matching card in real list
            page.keyboard.press("Enter")
            landing = page.evaluate(
                """() => {
                    const el = document.activeElement;
                    const li = el?.closest('.atlas-neighbors > li');
                    return {
                        inList: Boolean(li),
                        tag: el?.tagName || '',
                        href: el?.getAttribute?.('href') || '',
                        cardTitle: li?.dataset.chronologyTitle || '',
                        cardKey: li?.dataset.chronologyKey || '',
                        highlighted: Boolean(li?.classList.contains('is-chronology-highlighted')),
                    };
                }"""
            )
            assert landing["inList"] and landing["highlighted"], (
                f"Activation did not land on highlighted card: {landing}"
            )
            assert landing["cardTitle"] == fixture["target_title"], (
                f"Activated wrong card: {landing['cardTitle']!r} != {fixture['target_title']!r}"
            )
            assert landing["cardKey"] == selected_key, (
                f"Activated card key {landing['cardKey']!r} != selected node key {selected_key!r}"
            )
            report["checks"]["keyboard_hover_activation"] = {
                "initial_key": initial_key,
                "selected_key": selected_key,
                "readout": readout_at_target,
                "hover_non_displacing": True,
                "landing": landing,
            }
            ctx.close()

            # 5. Reduced motion context
            rm_ctx = browser.new_context(
                viewport={"width": 390, "height": 844}, reduced_motion="reduce"
            )
            rm_page = rm_ctx.new_page()
            guard.attach(rm_page)
            rm_page.on("pageerror", lambda err: console_errors.append(f"rm pageerror: {err}"))
            rm_page.goto(target_url, wait_until="networkidle")
            rm_page.locator("[data-atlas-chronology] > summary").click()
            rm_page.locator(
                "[data-atlas-chronology][data-chronology-state='ready'] svg.atlas-chrono-svg"
            ).wait_for()
            rm_info = rm_page.evaluate(
                """() => {
                    const durations = sel => {
                        const el = document.querySelector(sel);
                        return el ? { duration: getComputedStyle(el).transitionDuration, property: getComputedStyle(el).transitionProperty } : null;
                    };
                    return {
                        matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
                        summaryTransition: durations('.atlas-chronology > summary'),
                        ringTransition: durations('.atlas-chrono-ring'),
                        cardTransition: durations('.atlas-neighbors > li'),
                    };
                }"""
            )
            assert rm_info["matches"] is True, "Reduced motion media query did not match"
            for field in ("summaryTransition", "ringTransition", "cardTransition"):
                transition = rm_info[field]
                # Global reduced-motion uses an !important 0.01ms duration;
                # a property of none proves no property can transition.
                assert transition is None or transition["property"] == "none", (
                    f"Active transition under reduced motion: {field}={transition}"
                )
            rm_page.locator(
                f"svg.atlas-chrono-svg .atlas-chrono-node[data-node-key='{selected_key}']"
            ).click()
            rm_landed = rm_page.evaluate(
                "Boolean(document.activeElement?.closest('.atlas-neighbors > li'))"
            )
            assert rm_landed, (
                "Click activation under reduced motion did not focus matching list card"
            )
            report["checks"]["reduced_motion"] = {**rm_info, "click_landed_in_list": rm_landed}
            rm_ctx.close()

            # 6. No-JavaScript context
            nojs_ctx = browser.new_context(
                viewport={"width": 390, "height": 844}, java_script_enabled=False
            )
            nojs_page = nojs_ctx.new_page()
            guard.attach(nojs_page)
            d3_before_nojs = len(guard.d3_requests)
            nojs_resp = nojs_page.goto(target_url, wait_until="load")
            assert nojs_resp is not None and nojs_resp.status == 200
            nojs_page.locator("[data-atlas-chronology] > summary").click()
            nojs_state = nojs_page.evaluate(
                """() => ({
                    open: document.querySelector('[data-atlas-chronology]')?.open === true,
                    summaryVisible: Boolean(document.querySelector('.atlas-chronology-summary')?.offsetParent),
                    countsVisible: Boolean(document.querySelector('.atlas-chronology-counts')?.offsetParent),
                    fallbackVisible: Boolean(document.querySelector('[data-chronology-fallback]')?.offsetParent),
                    stageHidden: document.querySelector('[data-chronology-stage]')?.hidden === true,
                    neighborTitles: Array.from(document.querySelectorAll('.atlas-neighbors > li h4 a')).map(a => a.textContent.trim()),
                })"""
            )
            assert (
                nojs_state["open"] and nojs_state["summaryVisible"] and nojs_state["countsVisible"]
            )
            assert nojs_state["fallbackVisible"] and nojs_state["stageHidden"]
            assert fixture["target_title"] in nojs_state["neighborTitles"]
            assert len(guard.d3_requests) == d3_before_nojs, (
                "D3 requested while JavaScript is disabled"
            )
            nojs_png = output_dir / f"nojs-{browser_name}-390.png"
            nojs_page.locator("[data-atlas-chronology]").screenshot(path=str(nojs_png))
            report["checks"]["no_javascript"] = {
                "open": nojs_state["open"],
                "fallback_visible": nojs_state["fallbackVisible"],
                "stage_hidden": nojs_state["stageHidden"],
                "neighbor_count": len(nojs_state["neighborTitles"]),
                "screenshot": nojs_png.name,
            }
            nojs_ctx.close()

            # 7. D3 failure fallback context (aborted vendor bundle)
            fail_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            fail_page = fail_ctx.new_page()
            guard.attach(fail_page)
            fail_page.route("**/atlas-d3-7.9.2.min.js", lambda route: route.abort())
            fail_page.goto(target_url, wait_until="networkidle")
            fail_page.locator("[data-atlas-chronology] > summary").click()
            fail_page.locator(
                "[data-atlas-chronology][data-chronology-state='fallback']"
            ).wait_for()
            fallback_text = fail_page.locator("[data-chronology-fallback]").inner_text().strip()
            assert "n’a pas pu être chargée" in fallback_text, (
                f"Unexpected fallback text: {fallback_text!r}"
            )
            assert fail_page.locator("[data-chronology-stage]").is_hidden()
            fail_list = snapshot_neighbor_list(fail_page)
            assert any(
                item["title"] == fixture["target_title"] and item["detailHref"]
                for item in fail_list
            )
            fail_png = output_dir / f"d3-failure-{browser_name}-390.png"
            fail_page.locator("[data-atlas-chronology]").screenshot(path=str(fail_png))
            report["checks"]["d3_failure_fallback"] = {
                "fallback_text": fallback_text,
                "neighbor_count": len(fail_list),
                "screenshot": fail_png.name,
            }
            fail_ctx.close()
        finally:
            browser.close()

    assert not guard.cross_origin, f"Cross-origin requests detected: {guard.cross_origin}"
    assert not guard.mutations, f"Mutating HTTP requests detected: {guard.mutations}"
    assert not console_errors, f"Unexpected console/page errors: {console_errors}"

    report["checks"]["network_and_safety"] = {
        "total_requests": guard.total_requests,
        "cross_origin_requests": 0,
        "mutating_requests": 0,
        "console_errors": 0,
    }

    report_path = output_dir / f"report-{browser_name}.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--url",
        required=True,
        help="Origin URL of the running local CineVault app (e.g. http://127.0.0.1:5000)",
    )
    parser.add_argument(
        "--fixture",
        required=True,
        type=Path,
        help="Launcher JSON fixture containing v5.pivot.url, v5.actor, v5.target.title",
    )
    parser.add_argument(
        "--output", required=True, type=Path, help="Directory for screenshots and JSON report"
    )
    parser.add_argument(
        "--browser",
        choices=("chromium", "firefox"),
        default="chromium",
        help="Playwright browser engine",
    )
    args = parser.parse_args(argv)

    origin = parse_origin(args.url)
    fixture = load_fixture(args.fixture)
    report = run_replay(origin, fixture, args.output, args.browser)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
