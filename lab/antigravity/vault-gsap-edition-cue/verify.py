"""Playwright verification bench for the CineVault Vault edition-switch GSAP cue.

Usage examples:
    python lab/antigravity/vault-gsap-edition-cue/verify.py \\
        --url http://127.0.0.1:5000/films/<film-id> \\
        --output ./artifacts/vault-cue --browser chromium

    python lab/antigravity/vault-gsap-edition-cue/verify.py \\
        --fixture ./film-fixture.json --output ./artifacts/vault-cue --browser chromium

    # Local self-contained Flask/Jinja mode (no external server required):
    python lab/antigravity/vault-gsap-edition-cue/verify.py --output ./artifacts/vault-cue
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import json
import sys
import threading
from pathlib import Path
from typing import Any
from unittest.mock import Mock

REPO_ROOT = Path(__file__).resolve().parents[3]
VENDOR_BUNDLE = REPO_ROOT / "app" / "static" / "vendor" / "edition-gsap-3.15.1.min.js"
MOTION_MODULE = REPO_ROOT / "app" / "static" / "edition-motion.js"

DEFAULT_FIXTURE_FILM: dict[str, Any] = {
    "id": "vault-cue-fixture",
    "titre": "Les Enfants du Paradis",
    "annee": 1945,
    "realisateur": "Marcel Carné",
    "acteurs": ["Arletty", "Jean-Louis Barrault"],
    "synopsis": "Fresque de référence servant de fiche multi-éditions pour le banc Vault.",
    "genres": ["Drame", "Classique"],
    "support": "blu-ray",
    "copy_count": 3,
    "copy_supports": ["blu-ray", "dvd", "vhs"],
    "availability": {
        "total": 3,
        "available": 2,
        "reserved": 0,
        "free_copy_ids": ["copy-br-1", "copy-dvd-1"],
        "loaned_copy_ids": ["copy-vhs-1"],
    },
    "editions": [
        {
            "id": "ed-br-restored",
            "label": "Restauration Pathé 4K",
            "support": "blu-ray",
            "publisher": "Pathé Classique",
            "publication_year": 2022,
            "ean": "3388330051105",
        },
        {
            "id": "ed-dvd-collector",
            "label": "Coffret DVD Collector",
            "support": "dvd",
            "publisher": "Archives Cinéma",
            "publication_year": 2006,
            "ean": "3388330024406",
        },
        {
            "id": "ed-vhs-heritage",
            "label": "Cassette Patrimoine SECAM",
            "support": "vhs",
            "publisher": "Éditions du Boulevard",
            "publication_year": 1991,
            "ean": "3388330001001",
        },
    ],
    "copies": [
        {
            "id": "copy-br-1",
            "movie_id": "vault-cue-fixture",
            "edition_id": "ed-br-restored",
            "support": "blu-ray",
            "location": "Salle A · Travée 2",
            "condition": "good",
            "_etag": '"copy-br-1-v1"',
        },
        {
            "id": "copy-dvd-1",
            "movie_id": "vault-cue-fixture",
            "edition_id": "ed-dvd-collector",
            "support": "dvd",
            "location": "Salle B · Travée 4",
            "condition": "good",
            "_etag": '"copy-dvd-1-v1"',
        },
        {
            "id": "copy-vhs-1",
            "movie_id": "vault-cue-fixture",
            "edition_id": "ed-vhs-heritage",
            "support": "vhs",
            "location": "Réserve C · Rayonnage 1",
            "condition": "good",
            "_etag": '"copy-vhs-1-v1"',
        },
    ],
    "_etag": '"vault-cue-fixture-v1"',
}

CSP_INIT_SCRIPT = """
(() => {
  window.__vaultCueCspViolations = [];
  document.addEventListener("securitypolicyviolation", event => {
    window.__vaultCueCspViolations.push({
      violatedDirective: event.violatedDirective,
      effectiveDirective: event.effectiveDirective,
      blockedURI: event.blockedURI,
      sourceFile: event.sourceFile,
      lineNumber: event.lineNumber,
    });
  });
})();
"""


def _load_fixture_payload(fixture_path: Path | None) -> tuple[str | None, dict[str, Any]]:
    if fixture_path is None:
        return None, DEFAULT_FIXTURE_FILM
    raw = json.loads(fixture_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and isinstance(raw.get("url"), str) and not raw.get("editions"):
        return raw["url"], DEFAULT_FIXTURE_FILM
    film = raw.get("film", raw) if isinstance(raw, dict) else DEFAULT_FIXTURE_FILM
    explicit_url = raw.get("url") if isinstance(raw, dict) else None
    return explicit_url, film


@contextlib.contextmanager
def _local_flask_server(film: dict[str, Any]):
    """Run the real CineVault Flask/Jinja app locally with a mocked multi-edition film."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from werkzeug.serving import make_server

    from app import create_app

    api = Mock()
    api.get.return_value = film
    api.search.return_value = {"films": [film], "total": 1, "limit": 24, "offset": 0}
    api.loans.return_value = {
        "loans": [],
        "total": 0,
        "limit": 1,
        "offset": 0,
        "movies": {},
        "borrowers": {},
        "overdue_ids": [],
    }
    api.reservations.return_value = {
        "reservations": [],
        "positions": {},
        "ready_ids": [],
        "open_loan_ids": {},
        "total": 0,
        "limit": 24,
        "offset": 0,
        "movies": {},
        "users": {},
    }

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "synthetic-vault-cue-verification-session-key-32b",
            "ENTERPRISE_ENABLED": True,
            "API_CLIENT": api,
        }
    )
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/films/{film['id']}"
    finally:
        server.shutdown()
        thread.join(timeout=5)


def _new_tracked_page(
    browser,
    *,
    reduced_motion: str = "no-preference",
    java_script_enabled: bool = True,
    allow_network_console_errors: bool = False,
):
    context = browser.new_context(
        viewport={"width": 1280, "height": 840},
        reduced_motion=reduced_motion,
        java_script_enabled=java_script_enabled,
    )
    if java_script_enabled:
        context.add_init_script(CSP_INIT_SCRIPT)
    page = context.new_page()

    telemetry: dict[str, Any] = {
        "pageerrors": [],
        "console_errors": [],
        "motion_requests": [],
    }

    page.on("pageerror", lambda exc: telemetry["pageerrors"].append(str(exc)))

    def on_console(message):
        if message.type == "error":
            text = message.text
            if allow_network_console_errors and (
                "ERR_FAILED" in text or "Failed to load resource" in text
            ):
                return
            telemetry["console_errors"].append(text)

    page.on("console", on_console)

    def on_request(req):
        if "edition-gsap-3.15.1.min.js" in req.url or "edition-motion.js" in req.url:
            telemetry["motion_requests"].append({"url": req.url, "method": req.method})

    page.on("request", on_request)
    return context, page, telemetry


def _assert_clean_telemetry(page, telemetry: dict[str, Any], scenario: str) -> None:
    csp = page.evaluate("() => window.__vaultCueCspViolations || []")
    assert csp == [], f"[{scenario}] CSP violations detected: {csp}"
    assert telemetry["pageerrors"] == [], f"[{scenario}] pageerror: {telemetry['pageerrors']}"
    assert telemetry["console_errors"] == [], (
        f"[{scenario}] console errors: {telemetry['console_errors']}"
    )


def _read_dialog_snapshot(page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
          const dialog = document.querySelector("#edition-case-dialog");
          const choice = dialog.querySelector("#edition-case-choice");
          const option = choice.selectedOptions[0];
          const title = dialog.querySelector("#edition-case-title");
          const caseCue = dialog.querySelector("[data-edition-cue-case]");
          const model = dialog.querySelector(".vault-object");
          const scale = dialog.querySelector("[data-zoom]");
          const status = dialog.querySelector("[data-case-status]");
          const link = dialog.querySelector("[data-case-exemplars]");
          const rows = [...dialog.querySelectorAll(".edition-case-details > div")].filter(
            row => row.querySelector("[data-case-field]")
          );
          const fields = {};
          for (const node of dialog.querySelectorAll("[data-case-field]")) {
            fields[node.dataset.caseField] = node.textContent.trim();
          }
          return {
            open: dialog.open,
            mode: dialog.dataset.mode,
            cueState: dialog.dataset.editionCue ?? null,
            selectedValue: choice.value,
            selectedIndex: choice.selectedIndex,
            optionCount: choice.options.length,
            optionLabel: option ? option.textContent.trim() : "",
            optionFormat: option?.dataset.format ?? "",
            optionAnchor: option?.dataset.anchor ?? "",
            titleText: title.textContent.trim(),
            titleStyleAttr: title.getAttribute("style"),
            titleOpacity: parseFloat(getComputedStyle(title).opacity),
            caseCueStyleAttr: caseCue?.getAttribute("style") ?? null,
            caseCueTransform: caseCue ? getComputedStyle(caseCue).transform : "none",
            caseCueOpacity: caseCue ? parseFloat(getComputedStyle(caseCue).opacity) : 1,
            rowStyleAttrs: rows.map(r => r.getAttribute("style")),
            modelSupport: model.dataset.support ?? "",
            modelFace: model.dataset.vaultFace ?? "",
            modelAngleVar: model.style.getPropertyValue("--edition-case-angle").trim(),
            modelInlineTransform: model.style.getPropertyValue("transform").trim(),
            modelComputedTransform: getComputedStyle(model).transform,
            zoom: scale.dataset.zoom,
            statusText: status.textContent.trim(),
            linkHref: link.getAttribute("href"),
            activeId: document.activeElement?.id ?? "",
            fields,
            gsapLoaded: typeof window.gsap?.timeline === "function",
            gsapScripts: document.querySelectorAll('script[src*="edition-gsap-3.15.1.min.js"]').length,
          };
        }"""
    )


def _switch_edition_and_measure(page, target_index: int) -> dict[str, Any]:
    return page.evaluate(
        """(index) => {
          const dialog = document.querySelector("#edition-case-dialog");
          const choice = dialog.querySelector("#edition-case-choice");
          const title = dialog.querySelector("#edition-case-title");
          const status = dialog.querySelector("[data-case-status]");
          const model = dialog.querySelector(".vault-object");
          const link = dialog.querySelector("[data-case-exemplars]");
          const caseCue = dialog.querySelector("[data-edition-cue-case]");
          choice.focus();
          const expected = choice.options[index];
          const t0 = performance.now();
          choice.selectedIndex = index;
          choice.dispatchEvent(new Event("change", { bubbles: true }));
          const t1 = performance.now();
          return {
            timeToNewStateMs: Number((t1 - t0).toFixed(3)),
            expectedLabel: expected.textContent.trim(),
            actualTitle: title.textContent.trim(),
            expectedFormat: expected.dataset.format,
            actualSupport: model.dataset.support,
            expectedHref: "#" + expected.dataset.anchor,
            actualHref: link.getAttribute("href"),
            statusText: status.textContent.trim(),
            focusKeptOnSelect: document.activeElement === choice,
            cueStateImmediate: dialog.dataset.editionCue ?? null,
            caseCueTransformImmediate: getComputedStyle(caseCue).transform,
            caseCueOpacityImmediate: parseFloat(getComputedStyle(caseCue).opacity),
            titleOpacityImmediate: parseFloat(getComputedStyle(title).opacity),
            modelInlineTransform: model.style.getPropertyValue("transform").trim(),
            modelAngleVar: model.style.getPropertyValue("--edition-case-angle").trim(),
          };
        }""",
        target_index,
    )


def _collect_asset_budget() -> dict[str, Any]:
    if not (VENDOR_BUNDLE.is_file() and MOTION_MODULE.is_file()):
        return {"checked": False}
    vendor_bytes = VENDOR_BUNDLE.read_bytes()
    module_bytes = MOTION_MODULE.read_bytes()
    vendor_gz = len(gzip.compress(vendor_bytes, mtime=0))
    module_gz = len(gzip.compress(module_bytes, mtime=0))
    total_gz = vendor_gz + module_gz
    header = vendor_bytes[:320].decode("utf-8", errors="replace")
    assert "GSAP 3.15.1" in header, "GSAP 3.15.1 license header missing"
    assert "https://gsap.com/standard-license" in header, "GSAP Standard License URL missing"
    assert total_gz < 80 * 1024, f"On-demand gzip payload exceeds 80 KiB: {total_gz}"
    return {
        "checked": True,
        "vendor_raw_bytes": len(vendor_bytes),
        "vendor_gzip_bytes": vendor_gz,
        "module_raw_bytes": len(module_bytes),
        "module_gzip_bytes": module_gz,
        "on_demand_total_gzip_bytes": total_gz,
        "budget_limit_gzip_bytes": 80 * 1024,
        "within_budget": total_gz < 80 * 1024,
    }


def run_bench(url: str, browser_name: str, output_dir: Path | None) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, Any] = {
        "url": url,
        "browser": browser_name,
        "asset_budget": _collect_asset_budget(),
        "scenarios": {},
    }

    with sync_playwright() as p:
        launcher = getattr(p, browser_name)
        browser = launcher.launch(headless=True)
        try:
            # 1 & 2. Initial load (no eager GSAP) + Happy path + Face/Zoom/Drag isolation
            ctx, page, tel = _new_tracked_page(browser, reduced_motion="no-preference")
            page.goto(url, wait_until="networkidle")
            initial = _read_dialog_snapshot(page)
            assert initial["optionCount"] >= 2, (
                f"Target page must expose >=2 physical editions, found {initial['optionCount']}"
            )
            assert tel["motion_requests"] == [], (
                f"GSAP/motion must not load before dialog open: {tel['motion_requests']}"
            )
            assert not initial["gsapLoaded"], "window.gsap must not exist before dialog open"
            results["scenarios"]["initial_load_no_eager_gsap"] = {
                "passed": True,
                "option_count": initial["optionCount"],
                "motion_requests_before_open": len(tel["motion_requests"]),
            }

            # Open dialog and wait for on-demand GSAP + motion module
            page.locator("[data-open-edition-case]").first.click()
            page.wait_for_function(
                "() => document.querySelector('#edition-case-dialog').open === true"
            )
            page.wait_for_function(
                "() => typeof window.gsap?.timeline === 'function'", timeout=5000
            )
            page.wait_for_timeout(80)

            opened = _read_dialog_snapshot(page)
            assert opened["open"] is True
            assert opened["mode"] == "volume"
            assert opened["cueState"] is None, "Opening dialog must not trigger switch cue"
            assert opened["activeId"] == "edition-case-title"
            assert any("edition-gsap-3.15.1.min.js" in r["url"] for r in tel["motion_requests"])
            assert any("edition-motion.js" in r["url"] for r in tel["motion_requests"])
            if output_dir is not None:
                page.screenshot(path=str(output_dir / "01-before-switch.png"))

            # Switch to 2nd edition and measure immediate state update + mid-cue + post-cue
            switch_metrics = _switch_edition_and_measure(page, 1)
            assert switch_metrics["actualTitle"] == switch_metrics["expectedLabel"]
            assert switch_metrics["actualSupport"] == switch_metrics["expectedFormat"]
            assert switch_metrics["actualHref"] == switch_metrics["expectedHref"]
            assert switch_metrics["statusText"] == f"{switch_metrics['expectedLabel']} · Recto"
            assert switch_metrics["focusKeptOnSelect"] is True
            assert switch_metrics["timeToNewStateMs"] < 50.0
            assert switch_metrics["cueStateImmediate"] == "active"
            assert switch_metrics["caseCueTransformImmediate"] != "none"
            assert switch_metrics["caseCueOpacityImmediate"] == 1.0
            assert switch_metrics["titleOpacityImmediate"] >= 0.72
            assert switch_metrics["modelInlineTransform"] == ""
            assert switch_metrics["modelAngleVar"] == "-12deg"

            page.wait_for_timeout(45)
            mid = _read_dialog_snapshot(page)
            assert mid["cueState"] == "active"
            assert mid["caseCueTransform"] != "none"
            assert mid["caseCueOpacity"] == 1.0
            assert mid["modelInlineTransform"] == ""
            if output_dir is not None:
                page.screenshot(path=str(output_dir / "02-mid-cue.png"))

            page.wait_for_timeout(360)
            settled = _read_dialog_snapshot(page)
            assert settled["cueState"] is None
            assert settled["caseCueStyleAttr"] is None
            assert settled["titleStyleAttr"] is None
            assert all(attr is None for attr in settled["rowStyleAttrs"])
            assert settled["modelAngleVar"] == "-12deg"
            if output_dir is not None:
                page.screenshot(path=str(output_dir / "03-after-switch.png"))

            # Verify pointer drag works cleanly on the isolated .vault-object matrix
            stage_box = page.locator("[data-edition-stage]").bounding_box()
            assert stage_box is not None
            cx = stage_box["x"] + stage_box["width"] / 2
            cy = stage_box["y"] + stage_box["height"] / 2
            page.mouse.move(cx, cy)
            page.mouse.down()
            page.mouse.move(cx - 70, cy, steps=5)
            page.mouse.up()
            after_drag = _read_dialog_snapshot(page)
            assert after_drag["modelFace"] == "spine"
            assert after_drag["modelAngleVar"] == "90deg"

            _assert_clean_telemetry(page, tel, "happy_path_and_timing")
            results["scenarios"]["happy_path_and_timing"] = {
                "passed": True,
                "time_to_new_state_ms": switch_metrics["timeToNewStateMs"],
                "title_opacity_t0": switch_metrics["titleOpacityImmediate"],
                "case_cue_transform_t0": switch_metrics["caseCueTransformImmediate"],
                "post_cue_styles_clean": True,
                "post_cue_drag_face": after_drag["modelFace"],
            }

            # 3. Successive switches + mid-cue cancellation via face button, zoom, and pointerdown
            _switch_edition_and_measure(page, 0)
            page.wait_for_timeout(35)
            _switch_edition_and_measure(page, 1)
            page.wait_for_timeout(25)
            page.locator('[data-case-face="back"]').click()
            after_face_cancel = _read_dialog_snapshot(page)
            assert after_face_cancel["cueState"] is None
            assert after_face_cancel["caseCueStyleAttr"] is None
            assert after_face_cancel["titleStyleAttr"] is None
            assert all(attr is None for attr in after_face_cancel["rowStyleAttrs"])
            assert after_face_cancel["modelFace"] == "back"
            assert after_face_cancel["modelAngleVar"] == "180deg"

            # Mid-cue zoom cancellation
            _switch_edition_and_measure(page, 0)
            page.wait_for_timeout(25)
            page.locator('[data-case-zoom="1"]').click()
            after_zoom_cancel = _read_dialog_snapshot(page)
            assert after_zoom_cancel["cueState"] is None
            assert after_zoom_cancel["caseCueStyleAttr"] is None
            assert after_zoom_cancel["zoom"] == "115"

            # Mid-cue pointerdown cancellation
            _switch_edition_and_measure(page, 1)
            page.wait_for_timeout(25)
            page.mouse.move(cx, cy)
            page.mouse.down()
            during_drag = _read_dialog_snapshot(page)
            assert during_drag["cueState"] is None
            assert during_drag["caseCueStyleAttr"] is None
            page.mouse.up()

            _assert_clean_telemetry(page, tel, "successive_changes_and_cancellation")
            results["scenarios"]["successive_changes_and_cancellation"] = {
                "passed": True,
                "cancelled_by_face": True,
                "cancelled_by_zoom": True,
                "cancelled_by_pointerdown": True,
            }

            # 4. Immediate navigation ("Voir les exemplaires") + reopen reuse + immediate Escape close
            _switch_edition_and_measure(page, 0)
            page.wait_for_timeout(20)
            page.locator("[data-case-exemplars]").click()
            after_nav = _read_dialog_snapshot(page)
            assert after_nav["open"] is False
            assert after_nav["cueState"] is None
            assert after_nav["caseCueStyleAttr"] is None
            assert after_nav["activeId"] == after_nav["optionAnchor"]

            requests_before_reopen = len(tel["motion_requests"])
            page.locator("[data-open-edition-case]").first.click()
            page.wait_for_timeout(60)
            assert len(tel["motion_requests"]) == requests_before_reopen, (
                "Reopening dialog must reuse cached GSAP without refetching"
            )
            _switch_edition_and_measure(page, 1)
            page.wait_for_timeout(20)
            page.keyboard.press("Escape")
            after_escape = _read_dialog_snapshot(page)
            assert after_escape["open"] is False
            assert after_escape["cueState"] is None
            assert after_escape["caseCueStyleAttr"] is None
            assert after_escape["titleStyleAttr"] is None

            _assert_clean_telemetry(page, tel, "immediate_close_and_reopen")
            results["scenarios"]["immediate_close_and_reopen"] = {
                "passed": True,
                "navigation_anchor_focused": after_nav["activeId"],
                "reopen_refetch_count": len(tel["motion_requests"]) - requests_before_reopen,
                "escape_cancel_clean": True,
            }
            ctx.close()

            # 5. Slow startup (first switch happens before GSAP finishes loading)
            ctx, page, tel = _new_tracked_page(browser, reduced_motion="no-preference")

            pending_gsap = []

            def delay_gsap(route):
                pending_gsap.append(route)

            page.route("**/edition-gsap-3.15.1.min.js", delay_gsap)
            page.goto(url, wait_until="networkidle")
            page.locator("[data-open-edition-case]").first.click()
            page.wait_for_timeout(30)
            early = _switch_edition_and_measure(page, 1)
            assert early["actualTitle"] == early["expectedLabel"]
            assert early["actualSupport"] == early["expectedFormat"]
            assert early["statusText"] == f"{early['expectedLabel']} · Recto"
            assert early["cueStateImmediate"] is None, (
                "Early switch before GSAP load must complete without animation"
            )
            assert early["timeToNewStateMs"] < 50.0

            # Wait for delayed GSAP to finish arriving; ensure NO retroactive cue fires
            assert len(pending_gsap) == 1
            pending_gsap.pop().continue_()
            page.wait_for_function(
                "() => typeof window.gsap?.timeline === 'function'", timeout=5000
            )
            page.wait_for_timeout(120)
            after_late_load = _read_dialog_snapshot(page)
            assert after_late_load["cueState"] is None, "Late load must not replay stale switch"

            # Next switch now animates normally
            subsequent = _switch_edition_and_measure(page, 0)
            assert subsequent["cueStateImmediate"] == "active"
            page.wait_for_timeout(380)
            _assert_clean_telemetry(page, tel, "slow_startup_first_change_too_early")
            results["scenarios"]["slow_startup_first_change_too_early"] = {
                "passed": True,
                "early_switch_time_ms": early["timeToNewStateMs"],
                "early_switch_unanimated": True,
                "subsequent_switch_animated": True,
            }
            ctx.close()

            # 6. Load error graceful fallback + clean retry on next open
            ctx, page, tel = _new_tracked_page(
                browser,
                reduced_motion="no-preference",
                allow_network_console_errors=True,
            )
            page.route("**/edition-gsap-3.15.1.min.js", lambda route: route.abort("failed"))
            page.goto(url, wait_until="networkidle")
            page.locator("[data-open-edition-case]").first.click()
            page.wait_for_timeout(180)
            fallback = _switch_edition_and_measure(page, 1)
            assert fallback["actualTitle"] == fallback["expectedLabel"]
            assert fallback["actualSupport"] == fallback["expectedFormat"]
            assert fallback["cueStateImmediate"] is None
            failed_snap = _read_dialog_snapshot(page)
            assert failed_snap["gsapScripts"] == 0, "Failed GSAP <script> must be removed"

            # Close, restore network, reopen -> retry succeeds
            page.keyboard.press("Escape")
            page.unroute("**/edition-gsap-3.15.1.min.js")
            page.locator("[data-open-edition-case]").first.click()
            page.wait_for_function(
                "() => typeof window.gsap?.timeline === 'function'", timeout=5000
            )
            page.wait_for_timeout(60)
            assert _read_dialog_snapshot(page)["selectedIndex"] == 0
            retried = _switch_edition_and_measure(page, 1)
            assert retried["cueStateImmediate"] == "active"
            page.wait_for_timeout(380)
            _assert_clean_telemetry(page, tel, "load_error_and_retry")
            results["scenarios"]["load_error_and_retry"] = {
                "passed": True,
                "fallback_time_ms": fallback["timeToNewStateMs"],
                "retry_on_reopen_animated": True,
            }
            ctx.close()

            # 7A. Reduced motion from the start (0 GSAP requests, 0 open effect, flat mode)
            ctx, page, tel = _new_tracked_page(browser, reduced_motion="reduce")
            page.goto(url, wait_until="networkidle")
            page.locator("[data-open-edition-case]").first.click()
            page.wait_for_timeout(120)
            rm_open = _read_dialog_snapshot(page)
            assert rm_open["mode"] == "flat"
            assert rm_open["cueState"] is None
            assert rm_open["gsapLoaded"] is False
            assert tel["motion_requests"] == []
            rm_switch = _switch_edition_and_measure(page, 1)
            assert rm_switch["actualTitle"] == rm_switch["expectedLabel"]
            assert rm_switch["cueStateImmediate"] is None
            assert tel["motion_requests"] == []
            _assert_clean_telemetry(page, tel, "reduced_motion_initial")
            results["scenarios"]["reduced_motion_initial"] = {
                "passed": True,
                "motion_requests": 0,
                "switch_time_ms": rm_switch["timeToNewStateMs"],
            }
            ctx.close()

            # 7B. Reduced motion toggled MID-CUE
            ctx, page, tel = _new_tracked_page(browser, reduced_motion="no-preference")
            page.goto(url, wait_until="networkidle")
            page.locator("[data-open-edition-case]").first.click()
            page.wait_for_function(
                "() => typeof window.gsap?.timeline === 'function'", timeout=5000
            )
            page.wait_for_timeout(60)
            mid_toggle = _switch_edition_and_measure(page, 1)
            assert mid_toggle["cueStateImmediate"] == "active"
            page.wait_for_timeout(30)
            page.emulate_media(reduced_motion="reduce")
            page.wait_for_timeout(20)
            after_toggle = _read_dialog_snapshot(page)
            assert after_toggle["mode"] == "flat"
            assert after_toggle["cueState"] is None
            assert after_toggle["caseCueStyleAttr"] is None
            assert after_toggle["titleStyleAttr"] is None
            assert all(attr is None for attr in after_toggle["rowStyleAttrs"])
            next_under_rm = _switch_edition_and_measure(page, 0)
            assert next_under_rm["cueStateImmediate"] is None
            _assert_clean_telemetry(page, tel, "reduced_motion_mid_gesture")
            results["scenarios"]["reduced_motion_mid_gesture"] = {
                "passed": True,
                "cancelled_immediately_on_media_change": True,
                "subsequent_switch_unanimated": True,
            }
            ctx.close()

            # 8. JavaScript disabled: full dossier & editions remain usable
            ctx, page, tel = _new_tracked_page(browser, java_script_enabled=False)
            page.goto(url, wait_until="networkidle")
            assert page.locator("#editions").is_visible()
            assert page.locator(".edition-format").count() >= 2
            assert page.locator("#edition-comparison").is_visible()
            assert page.locator("[data-open-edition-case]:visible").count() == 0
            if output_dir is not None:
                page.screenshot(path=str(output_dir / "04-no-js.png"))
            results["scenarios"]["no_js_usable"] = {
                "passed": True,
                "edition_sections": page.locator(".edition-format").count(),
            }
            ctx.close()
        finally:
            browser.close()

    results["all_passed"] = all(item["passed"] for item in results["scenarios"].values())
    if output_dir is not None:
        (output_dir / "report.json").write_text(
            json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Playwright verification bench for CineVault Vault edition-switch GSAP cue."
    )
    parser.add_argument(
        "--url",
        default=None,
        help="Direct URL of a CineVault film detail page with at least two physical editions.",
    )
    parser.add_argument(
        "--fixture",
        type=Path,
        default=None,
        help="Optional JSON fixture file (film payload or {'url': ...}) for local Flask replay.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional directory where report.json and technical screenshots are written.",
    )
    parser.add_argument(
        "--browser",
        choices=("chromium", "firefox", "webkit"),
        default="chromium",
        help="Playwright browser engine to launch (default: chromium).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    fixture_url, fixture_film = _load_fixture_payload(args.fixture)
    target_url = args.url or fixture_url
    if target_url:
        report = run_bench(target_url, args.browser, args.output)
    else:
        with _local_flask_server(fixture_film) as local_url:
            report = run_bench(local_url, args.browser, args.output)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report.get("all_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
