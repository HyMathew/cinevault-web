"""Repeated motion benchmark for CineVault's Vault edition switch (baseline vs gsap).

Runs identical native keyboard interactions (Tab to #edition-case-choice + active
assertion, ArrowDown/ArrowUp to switch) across 10 independent repetitions per
viewport (390, 1440) and motion preference (normal, reduced-motion), plus a
short timestamped gesture capture series and interruption scenarios.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

OBSERVATION_WINDOW_MS = 500
DEFAULT_REPETITIONS = 10
VIEWPORTS = ({"width": 390, "height": 844}, {"width": 1440, "height": 900})
MOTION_MODES = (("normal", "no-preference"), ("reduced-motion", "reduce"))
# Deterministic 10-rep schedule covering all 3 editions (0, 1, 2) and ArrowDown/Up.
REP_SCHEDULE = (
    (0, "ArrowDown", 1),
    (2, "ArrowUp", 1),
    (1, "ArrowDown", 2),
    (1, "ArrowUp", 0),
    (0, "ArrowDown", 1),
    (2, "ArrowUp", 1),
    (1, "ArrowDown", 2),
    (1, "ArrowUp", 0),
    (0, "ArrowDown", 1),
    (2, "ArrowUp", 1),
)
CAPTURE_OFFSETS_MS = (0, 90, 180, 460)
LOCALHOST_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

INIT_BENCH_JS = """(() => {
  const csp = [];
  document.addEventListener("securitypolicyviolation", e => {
    csp.push({ directive: e.effectiveDirective, uri: e.blockedURI });
  });
  const q = () => {
    const d = document.querySelector("#edition-case-dialog");
    return {
      d, choice: d?.querySelector("#edition-case-choice") ?? null,
      title: d?.querySelector("#edition-case-title") ?? null,
      model: d?.querySelector(".vault-object") ?? null,
      cue: d?.querySelector("[data-edition-cue-case]") ?? null,
      status: d?.querySelector("[data-case-status]") ?? null,
      sup: d?.querySelector('.edition-case-details [data-case-field="support"]') ?? null,
      rows: d ? [...d.querySelectorAll(".edition-case-details > div")]
        .filter(r => r.querySelector("[data-case-field]")) : [],
    };
  };
  const snapshot = () => {
    const { d, choice, title, model, cue, status, sup, rows } = q();
    const cueStyle = cue ? cue.getAttribute("style") : null;
    const cueTf = cue ? getComputedStyle(cue).transform : null;
    const cueOp = cue ? Number(getComputedStyle(cue).opacity) : null;
    const titleStyle = title ? title.getAttribute("style") : null;
    const titleOp = title ? Number(getComputedStyle(title).opacity) : null;
    const rowsClean = rows.every(r => r.getAttribute("style") === null);
    const modelTf = model ? model.style.getPropertyValue("transform").trim() : "";
    const cueState = d?.dataset.editionCue ?? null;
    const stylesClean = Boolean(
      cueState === null && cueStyle === null && titleStyle === null && rowsClean &&
      modelTf === "" && titleOp === 1 && (!cue || (cueTf === "none" && cueOp === 1))
    );
    return {
      open: Boolean(d?.open), mode: d?.dataset.mode ?? null,
      has_motion_attrs: Boolean(d?.dataset.motionVendor && d?.dataset.motionModule),
      case_cue_present: Boolean(cue), cue_state: cueState,
      selected_index: choice ? choice.selectedIndex : -1,
      title_text: title ? title.textContent.trim() : "",
      detail_support_text: sup ? sup.textContent.trim() : "",
      model_support: model?.dataset.support ?? "", model_face: model?.dataset.vaultFace ?? "",
      model_angle_var: model ? model.style.getPropertyValue("--edition-case-angle").trim() : "",
      model_inline_transform: modelTf, status_text: status ? status.textContent.trim() : "",
      active_element_id: document.activeElement?.id ?? "",
      active_element_tag: document.activeElement?.tagName ?? "",
      focus_kept_on_select: Boolean(choice && document.activeElement === choice),
      styles_clean: stylesClean, gsap_loaded: typeof window.gsap?.timeline === "function",
      styles: {
        case_cue: cueStyle, case_cue_transform: cueTf, case_cue_opacity: cueOp,
        title: titleStyle, title_opacity: titleOp, rows_clean: rowsClean,
      },
    };
  };

  let run = null, capT0 = null;
  const arm = ({ windowMs, expectedChanges }) => {
    const { d, choice, title, model, cue, sup, rows } = q();
    const ltOk = typeof PerformanceObserver === "function" &&
      Array.isArray(PerformanceObserver.supportedEntryTypes) &&
      PerformanceObserver.supportedEntryTypes.includes("longtask");
    const s = {
      done: false, windowMs, expectedChanges, changeCount: 0, tFirst: null, tLast: null,
      changes: [], cueObserved: false, tSettled: null, rafs: [], ltOk, longTasks: [], res: null,
    };
    s.promise = new Promise(r => { s.res = r; });
    const domOk = c => title.textContent.trim() === c.label &&
      model.dataset.support === c.fmt && (!sup || sup.textContent.trim() === c.sup);
    const cueActive = () => d.dataset.editionCue === "active" ||
      Boolean(cue?.getAttribute("style")) || Boolean(title.getAttribute("style")) ||
      rows.some(r => Boolean(r.getAttribute("style")));
    const checkDom = (src, now) => {
      const c = s.changes[s.changes.length - 1];
      if (c && c.tDom === null && domOk(c)) { c.tDom = now; c.src = src; }
    };
    const checkMotion = now => {
      if (!s.changeCount) return;
      if (cueActive()) { s.cueObserved = true; s.tSettled = null; return; }
      if (s.cueObserved && s.changeCount >= s.expectedChanges &&
          s.tSettled === null && snapshot().styles_clean) s.tSettled = now;
    };
    let ltObs = null;
    if (ltOk) {
      ltObs = new PerformanceObserver(list => {
        for (const e of list.getEntries()) {
          s.longTasks.push({ startTime: e.startTime, duration: e.duration });
        }
      });
      ltObs.observe({ type: "longtask", buffered: false });
    }
    const domObs = new MutationObserver(() => {
      const now = performance.now();
      checkDom("mutation_observer", now);
      checkMotion(now);
    });
    const finish = () => {
      if (s.done) return;
      s.done = true;
      domObs.disconnect();
      if (ltObs) ltObs.disconnect();
      d.removeEventListener("change", onCap, true);
      d.removeEventListener("change", onBub, false);
      s.res();
    };
    const tick = () => {
      if (s.done || s.tFirst === null) return;
      const now = performance.now();
      s.rafs.push(now);
      checkDom("raf", now);
      checkMotion(now);
      if (s.changeCount >= s.expectedChanges && now - s.tLast >= s.windowMs) return finish();
      requestAnimationFrame(tick);
    };
    const onCap = e => {
      if (e.target !== choice || s.done) return;
      const now = performance.now();
      const opt = choice.selectedOptions[0];
      s.changeCount += 1;
      if (s.tFirst === null) {
        s.tFirst = now;
        domObs.observe(d, { attributes: true, attributeFilter: ["data-edition-cue"] });
        domObs.observe(title, {
          childList: true, characterData: true, subtree: true,
          attributes: true, attributeFilter: ["style"],
        });
        domObs.observe(model, { attributes: true, attributeFilter: ["data-support"] });
        if (sup) domObs.observe(sup, { childList: true, characterData: true, subtree: true });
        if (cue) domObs.observe(cue, { attributes: true, attributeFilter: ["style"] });
        requestAnimationFrame(tick);
      }
      s.tLast = now;
      s.tSettled = null;
      s.changes.push({
        tChange: now, tDom: null, src: null, idx: choice.selectedIndex,
        label: opt ? opt.textContent.trim() : "", fmt: opt?.dataset.format ?? "",
        sup: opt?.dataset.support ?? "",
      });
    };
    const onBub = e => {
      if (e.target !== choice || s.done) return;
      const now = performance.now();
      checkDom("change_bubble", now);
      checkMotion(now);
    };
    d.addEventListener("change", onCap, true);
    d.addEventListener("change", onBub, false);
    run = { s, finish };
  };
  const collect = async ({ timeoutMs }) => {
    let timedOut = false;
    await Promise.race([
      run.s.promise,
      new Promise(r => setTimeout(() => { timedOut = true; r(); }, timeoutMs)),
    ]);
    run.finish();
    const s = run.s;
    const rd = v => Number(v.toFixed(3));
    const tEnd = s.tLast !== null ? s.tLast + s.windowMs : null;
    const lt = s.ltOk && s.tFirst !== null && tEnd !== null
      ? s.longTasks.filter(t => t.startTime + t.duration >= s.tFirst && t.startTime <= tEnd) : [];
    const deltas = s.rafs.slice(1).map((t, i) => rd(t - s.rafs[i]));
    const firstFrame = s.tLast !== null ? s.rafs.find(ts => ts >= s.tLast) ?? null : null;
    const last = s.changes[s.changes.length - 1] ?? null;
    return {
      timedOut, changeCount: s.changeCount, frameCount: s.rafs.length, rafDeltasMs: deltas,
      changes: s.changes.map(c => ({
        selected_index: c.idx, dom_source: c.src,
        dom_update_ms: c.tDom !== null ? rd(c.tDom - c.tChange) : null,
        offset_from_first_ms: rd(c.tChange - s.tFirst),
      })),
      domUpdateMs: last && last.tDom !== null ? rd(last.tDom - last.tChange) : null,
      firstFrameMs: firstFrame !== null && s.tLast !== null ? rd(firstFrame - s.tLast) : null,
      cueObserved: s.cueObserved, longTasksSupported: s.ltOk,
      motionStabilizationMs: s.cueObserved && s.tSettled !== null && s.tLast !== null
        ? rd(s.tSettled - s.tLast) : null,
      longTasks: lt.map(t => ({
        start_offset_ms: rd(t.startTime - s.tFirst), duration_ms: rd(t.duration),
      })),
    };
  };
  const armCapture = () => {
    const { d, choice } = q();
    capT0 = null;
    const fn = e => {
      if (e.target !== choice) return;
      capT0 = performance.now();
      d.removeEventListener("change", fn, true);
    };
    d.addEventListener("change", fn, true);
  };
  window.__vaultBench = {
    csp, snapshot, arm, collect, armCapture,
    capElapsed: () => (capT0 === null ? null : Number((performance.now() - capT0).toFixed(2))),
  };
})();"""


def _percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * (p / 100.0)
    lo, hi = math.floor(pos), math.ceil(pos)
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo), 3)


def _summarize(values: list[float]) -> dict[str, float | None] | None:
    if not values:
        return None
    return {
        "min": round(min(values), 3),
        "median": round(statistics.median(values), 3),
        "p95": _percentile(values, 95.0),
        "max": round(max(values), 3),
    }


def _validate_localhost_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in LOCALHOST_HOSTS:
        raise ValueError(f"--url must target localhost/127.0.0.1/::1, got: {url!r}")
    return f"{parsed.scheme}://{parsed.netloc}"


def _open_context(browser, viewport: dict[str, int], reduced_motion: str, origin: str):
    ctx = browser.new_context(viewport=viewport, reduced_motion=reduced_motion)
    ctx.add_init_script(INIT_BENCH_JS)
    page = ctx.new_page()
    tel: dict[str, Any] = {"pageerrors": [], "console": [], "motion_reqs": [], "external": []}
    page.on("pageerror", lambda exc: tel["pageerrors"].append(str(exc)))
    page.on("console", lambda m: tel["console"].append(m.text) if m.type == "error" else None)

    def on_req(req) -> None:
        p = urlparse(req.url)
        if p.scheme in {"http", "https"} and f"{p.scheme}://{p.netloc}" != origin:
            tel["external"].append(req.url)
        if "edition-gsap" in req.url or "edition-motion.js" in req.url:
            tel["motion_reqs"].append(req.url)

    page.on("request", on_req)
    return ctx, page, tel


def _assert_clean_telemetry(page, tel: dict[str, Any], label: str) -> dict[str, int]:
    csp = page.evaluate("() => window.__vaultBench.csp")
    assert csp == [], f"[{label}] CSP violations: {csp}"
    assert tel["pageerrors"] == [], f"[{label}] pageerrors: {tel['pageerrors']}"
    assert tel["console"] == [], f"[{label}] console errors: {tel['console']}"
    assert tel["external"] == [], f"[{label}] non-localhost requests: {tel['external']}"
    return {"csp_violations": 0, "errors": 0, "motion_requests": len(tel["motion_reqs"])}


def _prepare_dialog(
    page, url: str, start_idx: int, variant: str, reduced_motion: str, tel: dict[str, Any]
) -> tuple[list[dict[str, Any]], int]:
    page.goto(url, wait_until="networkidle")
    editions = page.evaluate(
        """() => [...document.querySelectorAll("#edition-case-choice option")].map((o, i) => ({
          index: i, value: o.value, label: o.textContent.trim(),
          format: o.dataset.format ?? "", support: o.dataset.support ?? "",
        }))"""
    )
    assert len(editions) >= 3, f"Expected >= 3 editions, found {len(editions)}"
    triggers = page.locator("[data-open-edition-case]")
    assert triggers.count() >= 3, f"Expected >= 3 dialog triggers, found {triggers.count()}"

    pre = page.evaluate("() => window.__vaultBench.snapshot()")
    assert (pre["has_motion_attrs"] and pre["case_cue_present"]) == (variant == "gsap"), (
        f"Page markup mismatch for --variant {variant}"
    )
    assert not pre["gsap_loaded"] and tel["motion_reqs"] == []

    triggers.nth(start_idx).click()
    page.wait_for_function("() => document.querySelector('#edition-case-dialog')?.open === true")
    if variant == "gsap" and reduced_motion == "no-preference":
        page.wait_for_function(
            """() => typeof window.gsap?.timeline === "function" &&
              performance.getEntriesByType("resource").some(
                e => e.name.includes("edition-motion.js") && e.responseEnd > 0
              )""",
            timeout=5000,
        )
    page.evaluate(
        """async () => {
          if (document.fonts?.ready) await document.fonts.ready;
          const img = document.querySelector("#edition-case-dialog [data-edition-stage] img");
          if (img && !img.complete) {
            await Promise.race([
              new Promise(r => {
                img.addEventListener("load", r, { once: true });
                img.addEventListener("error", r, { once: true });
              }),
              new Promise(r => setTimeout(r, 800)),
            ]);
          }
          await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        }"""
    )
    page.wait_for_timeout(45)

    opened = page.evaluate("() => window.__vaultBench.snapshot()")
    assert opened["open"] and opened["selected_index"] == start_idx
    assert opened["active_element_id"] == "edition-case-title"
    if variant == "baseline" or reduced_motion == "reduce":
        assert not opened["gsap_loaded"] and tel["motion_reqs"] == []

    for step in range(1, 21):
        page.keyboard.press("Tab")
        if page.evaluate("() => document.activeElement?.id === 'edition-case-choice'"):
            assert page.evaluate(
                "() => document.activeElement === document.querySelector('#edition-case-choice')"
            )
            return editions, step
    raise AssertionError("Could not reach #edition-case-choice via Tab within 20 presses")


def _format_perf(raw: dict[str, Any], expect_cue: bool) -> tuple[dict[str, Any], list[float]]:
    deltas: list[float] = raw["rafDeltasMs"]
    settled_ok = raw["motionStabilizationMs"] is not None
    status = (
        "no_cue_observed"
        if not raw["cueObserved"]
        else ("settled" if settled_ok else "not_settled_within_window")
    )
    if expect_cue:
        assert raw["cueObserved"] and status == "settled"
    else:
        assert not raw["cueObserved"] and raw["motionStabilizationMs"] is None
    entries = raw["longTasks"]
    lt = (
        {
            "supported": True,
            "count": len(entries),
            "total_duration_ms": round(sum(t["duration_ms"] for t in entries), 3),
            "max_duration_ms": (
                round(max(t["duration_ms"] for t in entries), 3) if entries else 0.0
            ),
            "entries": entries,
        }
        if raw["longTasksSupported"]
        else {"supported": False, "count": None, "total_duration_ms": None, "max_duration_ms": None}
    )
    return {
        "observation_window_ms": OBSERVATION_WINDOW_MS,
        "dom_update_ms": raw["domUpdateMs"],
        "first_frame_after_change_ms": raw["firstFrameMs"],
        "cue_observed": raw["cueObserved"],
        "motion_status": status,
        "motion_stabilization_ms": raw["motionStabilizationMs"],
        "raf": {
            "frame_count": raw["frameCount"],
            "deltas_count": len(deltas),
            "p50_ms": _percentile(deltas, 50.0),
            "p95_ms": _percentile(deltas, 95.0),
            "max_ms": round(max(deltas), 3) if deltas else None,
        },
        "long_tasks": lt,
    }, deltas


def _post_view(snap: dict[str, Any]) -> dict[str, Any]:
    return {
        k: snap[k]
        for k in (
            "active_element_id",
            "focus_kept_on_select",
            "cue_state",
            "styles_clean",
            "styles",
            "model_angle_var",
            "model_inline_transform",
            "mode",
        )
    }


def _run_matrix_cell(
    browser,
    *,
    url: str,
    origin: str,
    variant: str,
    viewport: dict[str, int],
    motion_name: str,
    reduced_motion: str,
    repetitions: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    label = f"{viewport['width']}_{motion_name}"
    expect_cue = variant == "gsap" and reduced_motion == "no-preference"
    reps_out, pooled_deltas, editions_ref = [], [], []

    for idx in range(repetitions):
        start_idx, key, target_idx = REP_SCHEDULE[idx % len(REP_SCHEDULE)]
        ctx, page, tel = _open_context(browser, viewport, reduced_motion, origin)
        try:
            editions, tab_steps = _prepare_dialog(
                page, url, start_idx, variant, reduced_motion, tel
            )
            editions_ref, exp = editions, editions[target_idx]
            page.evaluate(
                "o => window.__vaultBench.arm(o)",
                {"windowMs": OBSERVATION_WINDOW_MS, "expectedChanges": 1},
            )
            page.keyboard.press(key)
            raw = page.evaluate("o => window.__vaultBench.collect(o)", {"timeoutMs": 3000})
            post = page.evaluate("() => window.__vaultBench.snapshot()")
            tel_sum = _assert_clean_telemetry(page, tel, f"{label}#rep{idx + 1}")

            assert not raw["timedOut"] and raw["changeCount"] == 1
            assert post["selected_index"] == target_idx and post["title_text"] == exp["label"]
            assert post["model_support"] == exp["format"]
            assert post["detail_support_text"] == exp["support"]
            assert post["status_text"] == f"{exp['label']} · Recto"
            assert post["focus_kept_on_select"] and post["styles_clean"]
            assert post["model_angle_var"] == "-12deg"

            perf, deltas = _format_perf(raw, expect_cue)
            pooled_deltas.extend(deltas)
            reps_out.append(
                {
                    "rep": idx + 1,
                    "start_index": start_idx,
                    "key": key,
                    "target_index": target_idx,
                    "tab_steps": tab_steps,
                    "focus_before_key_ok": True,
                    **perf,
                    "post_gesture": _post_view(post),
                    "telemetry": tel_sum,
                }
            )
        finally:
            ctx.close()

    dom_vals = [r["dom_update_ms"] for r in reps_out if r["dom_update_ms"] is not None]
    frame_vals = [
        r["first_frame_after_change_ms"]
        for r in reps_out
        if r["first_frame_after_change_ms"] is not None
    ]
    motion_vals = [
        r["motion_stabilization_ms"] for r in reps_out if r["motion_stabilization_ms"] is not None
    ]
    rep_p95s = [r["raf"]["p95_ms"] for r in reps_out if r["raf"]["p95_ms"] is not None]
    rep_maxs = [r["raf"]["max_ms"] for r in reps_out if r["raf"]["max_ms"] is not None]
    lt_ok = any(r["long_tasks"]["supported"] for r in reps_out)
    summary = {
        "repetitions": len(reps_out),
        "observation_window_ms": OBSERVATION_WINDOW_MS,
        "cue_observed_count": sum(1 for r in reps_out if r["cue_observed"]),
        "dom_update_ms": _summarize(dom_vals),
        "first_frame_after_change_ms": _summarize(frame_vals),
        "motion_stabilization_ms": _summarize(motion_vals),
        "motion_note": (
            None
            if motion_vals
            else f"No motion cue observed; evaluated over fixed {OBSERVATION_WINDOW_MS} ms window."
        ),
        "raf_frame_delta_ms": {
            "pooled_p50": _percentile(pooled_deltas, 50.0),
            "pooled_p95": _percentile(pooled_deltas, 95.0),
            "pooled_max": round(max(pooled_deltas), 3) if pooled_deltas else None,
            "rep_p95_median": round(statistics.median(rep_p95s), 3) if rep_p95s else None,
            "rep_max_max": round(max(rep_maxs), 3) if rep_maxs else None,
            "mean_frame_count": round(
                statistics.mean(r["raf"]["frame_count"] for r in reps_out), 2
            ),
        },
        "long_tasks": (
            {
                "supported": True,
                "total_count": sum(r["long_tasks"]["count"] for r in reps_out),
                "max_duration_ms": round(
                    max(r["long_tasks"]["max_duration_ms"] for r in reps_out), 3
                ),
            }
            if lt_ok
            else {"supported": False, "total_count": None, "max_duration_ms": None}
        ),
        "styles_clean_count": sum(1 for r in reps_out if r["post_gesture"]["styles_clean"]),
        "focus_preserved_count": sum(
            1 for r in reps_out if r["post_gesture"]["focus_kept_on_select"]
        ),
        "tab_steps_observed": sorted({r["tab_steps"] for r in reps_out}),
        "motion_requests_total": sum(r["telemetry"]["motion_requests"] for r in reps_out),
        "all_checks_passed": True,
    }
    return editions_ref, {
        "viewport": viewport,
        "reduced_motion": reduced_motion,
        "observation_window_ms": OBSERVATION_WINDOW_MS,
        "summary": summary,
        "repetitions": reps_out,
    }


def _run_capture_series(
    browser, *, url: str, origin: str, variant: str, viewport: dict[str, int], captures_root: Path
) -> list[dict[str, Any]]:
    width = viewport["width"]
    out_dir = captures_root / f"{width}-normal"
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx, page, tel = _open_context(browser, viewport, "no-preference", origin)
    frames: list[dict[str, Any]] = []
    try:
        editions, tab_steps = _prepare_dialog(page, url, 0, variant, "no-preference", tel)
        before = page.evaluate("() => window.__vaultBench.snapshot()")
        before_file = out_dir / "00-before.png"
        page.screenshot(path=str(before_file))
        frames.append(
            {
                "phase": "before",
                "file": before_file.relative_to(captures_root.parent).as_posix(),
                "tab_steps": tab_steps,
                "target_offset_ms": None,
                "actual_before_ms": 0.0,
                "actual_after_ms": 0.0,
                "cue_state": before["cue_state"],
                "title_text": before["title_text"],
                "model_support": before["model_support"],
                "styles": before["styles"],
            }
        )
        page.evaluate("() => window.__vaultBench.armCapture()")
        page.keyboard.press("ArrowDown")
        page.wait_for_function("() => window.__vaultBench.capElapsed() !== null", timeout=2000)

        for idx, target_ms in enumerate(CAPTURE_OFFSETS_MS, start=1):
            elapsed = page.evaluate("() => window.__vaultBench.capElapsed()")
            if elapsed < target_ms:
                page.wait_for_timeout(int(target_ms - elapsed))
            info = page.evaluate(
                "() => ({ t: window.__vaultBench.capElapsed(), "
                "snap: window.__vaultBench.snapshot() })"
            )
            suffix = "-settled" if target_ms == CAPTURE_OFFSETS_MS[-1] else ""
            shot = out_dir / f"{idx:02d}-t{int(round(info['t'])):04d}ms{suffix}.png"
            page.screenshot(path=str(shot))
            snap = info["snap"]
            frames.append(
                {
                    "phase": "settled" if suffix else "gesture",
                    "file": shot.relative_to(captures_root.parent).as_posix(),
                    "target_offset_ms": target_ms,
                    "actual_before_ms": info["t"],
                    "actual_after_ms": page.evaluate("() => window.__vaultBench.capElapsed()"),
                    "cue_state": snap["cue_state"],
                    "title_text": snap["title_text"],
                    "model_support": snap["model_support"],
                    "styles": snap["styles"],
                    "styles_clean": snap["styles_clean"],
                    "focus_kept_on_select": snap["focus_kept_on_select"],
                }
            )

        final_snap = page.evaluate("() => window.__vaultBench.snapshot()")
        assert final_snap["selected_index"] == 1
        assert final_snap["title_text"] == editions[1]["label"]
        assert final_snap["styles_clean"] and final_snap["focus_kept_on_select"]
        _assert_clean_telemetry(page, tel, f"capture_{width}_normal")
    finally:
        ctx.close()
    return frames


def _run_interruptions(
    browser, *, url: str, origin: str, variant: str, captures_root: Path
) -> dict[str, Any]:
    expect_cue = variant == "gsap"
    out: dict[str, Any] = {}
    for vp in VIEWPORTS:
        w = vp["width"]
        shot_dir = captures_root / f"interruption-{w}-normal"
        shot_dir.mkdir(parents=True, exist_ok=True)
        ctx, page, tel = _open_context(browser, vp, "no-preference", origin)
        try:
            editions, tab_steps = _prepare_dialog(page, url, 0, variant, "no-preference", tel)
            page.evaluate(
                "o => window.__vaultBench.arm(o)",
                {"windowMs": OBSERVATION_WINDOW_MS, "expectedChanges": 3},
            )
            page.keyboard.press("ArrowDown")
            page.wait_for_timeout(40)
            page.keyboard.press("ArrowDown")
            page.wait_for_timeout(40)
            page.keyboard.press("ArrowUp")
            raw = page.evaluate("o => window.__vaultBench.collect(o)", {"timeoutMs": 3500})
            post = page.evaluate("() => window.__vaultBench.snapshot()")
            shot = shot_dir / "rapid-retrigger-settled.png"
            page.screenshot(path=str(shot))
            tel_sum = _assert_clean_telemetry(page, tel, f"rapid_retrigger_{w}")
            assert not raw["timedOut"] and raw["changeCount"] == 3 and post["selected_index"] == 1
            assert post["title_text"] == editions[1]["label"]
            assert post["model_support"] == editions[1]["format"]
            assert post["focus_kept_on_select"] and post["styles_clean"]
            perf, _ = _format_perf(raw, expect_cue)
            out[f"rapid_retrigger_{w}_normal"] = {
                "scenario": "rapid_retrigger_keyboard",
                "viewport": vp,
                "tab_steps": tab_steps,
                "changes": raw["changes"],
                **perf,
                "post_gesture": _post_view(post),
                "screenshot": shot.relative_to(captures_root.parent).as_posix(),
                "telemetry": tel_sum,
                "passed": True,
            }
        finally:
            ctx.close()

    vp = VIEWPORTS[1]
    shot_dir = captures_root / f"interruption-{vp['width']}-normal"
    ctx, page, tel = _open_context(browser, vp, "no-preference", origin)
    try:
        editions, tab_steps = _prepare_dialog(page, url, 0, variant, "no-preference", tel)
        page.evaluate(
            "o => window.__vaultBench.arm(o)",
            {"windowMs": OBSERVATION_WINDOW_MS, "expectedChanges": 1},
        )
        page.keyboard.press("ArrowDown")
        page.wait_for_timeout(40)
        pre_cancel = page.evaluate("() => window.__vaultBench.snapshot()")
        page.locator('[data-case-face="back"]').click()
        immediate = page.evaluate("() => window.__vaultBench.snapshot()")
        raw = page.evaluate("o => window.__vaultBench.collect(o)", {"timeoutMs": 3000})
        settled = page.evaluate("() => window.__vaultBench.snapshot()")
        shot = shot_dir / "face-cancel-settled.png"
        page.screenshot(path=str(shot))
        tel_sum = _assert_clean_telemetry(page, tel, "face_cancel_1440")
        assert not raw["timedOut"] and raw["changeCount"] == 1
        assert immediate["cue_state"] is None and immediate["styles_clean"]
        assert immediate["model_face"] == "back" and immediate["model_angle_var"] == "180deg"
        assert settled["selected_index"] == 1 and settled["title_text"] == editions[1]["label"]
        assert settled["cue_state"] is None and settled["styles_clean"]
        assert settled["model_face"] == "back"
        perf, _ = _format_perf(raw, expect_cue)
        out["mid_gesture_face_cancel_1440_normal"] = {
            "scenario": "mid_gesture_face_cancel",
            "viewport": vp,
            "tab_steps": tab_steps,
            "cue_active_before_cancel": pre_cancel["cue_state"] == "active",
            "immediate_after_cancel": {
                "cue_state": immediate["cue_state"],
                "styles_clean": immediate["styles_clean"],
                "model_face": immediate["model_face"],
                "model_angle_var": immediate["model_angle_var"],
                "active_tag": immediate["active_element_tag"],
            },
            **perf,
            "screenshot": shot.relative_to(captures_root.parent).as_posix(),
            "telemetry": tel_sum,
            "passed": True,
        }
    finally:
        ctx.close()
    return out


def run_benchmark(
    *, url: str, output_root: Path, browser_name: str, variant: str, repetitions: int
) -> dict[str, Any]:
    origin = _validate_localhost_url(url)
    from playwright.sync_api import sync_playwright

    run_dir = output_root / variant / browser_name
    captures_root = run_dir / "captures"
    captures_root.mkdir(parents=True, exist_ok=True)
    matrix, captures, editions_ref = {}, {}, []

    with sync_playwright() as p:
        browser = getattr(p, browser_name).launch(headless=True)
        try:
            for vp in VIEWPORTS:
                for motion_name, reduced_motion in MOTION_MODES:
                    editions_ref, matrix[f"{vp['width']}_{motion_name}"] = _run_matrix_cell(
                        browser,
                        url=url,
                        origin=origin,
                        variant=variant,
                        viewport=vp,
                        motion_name=motion_name,
                        reduced_motion=reduced_motion,
                        repetitions=repetitions,
                    )
            for vp in VIEWPORTS:
                captures[f"{vp['width']}_normal"] = _run_capture_series(
                    browser,
                    url=url,
                    origin=origin,
                    variant=variant,
                    viewport=vp,
                    captures_root=captures_root,
                )
            interruptions = _run_interruptions(
                browser, url=url, origin=origin, variant=variant, captures_root=captures_root
            )
        finally:
            browser.close()

    report = {
        "meta": {
            "url": url,
            "variant": variant,
            "browser": browser_name,
            "repetitions_per_cell": repetitions,
            "observation_window_ms": OBSERVATION_WINDOW_MS,
            "viewports": VIEWPORTS,
            "motion_modes": [m[0] for m in MOTION_MODES],
            "editions": editions_ref,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        },
        "matrix": matrix,
        "captures": captures,
        "interruptions": interruptions,
        "all_passed": (
            all(c["summary"]["all_checks_passed"] for c in matrix.values())
            and all(i["passed"] for i in interruptions.values())
        ),
    }
    (run_dir / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Repeated motion measurement bench for CineVault Vault edition switch."
    )
    parser.add_argument("--url", required=True, help="Localhost URL of a 3-edition film page.")
    parser.add_argument("--output", type=Path, required=True, help="Output root directory.")
    parser.add_argument("--browser", choices=("chromium", "firefox"), default="chromium")
    parser.add_argument("--variant", choices=("baseline", "gsap"), required=True)
    parser.add_argument("--repetitions", type=int, default=DEFAULT_REPETITIONS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.repetitions < 1:
        raise SystemExit("--repetitions must be >= 1")
    t0 = time.monotonic()
    report = run_benchmark(
        url=args.url,
        output_root=args.output,
        browser_name=args.browser,
        variant=args.variant,
        repetitions=args.repetitions,
    )
    print(
        json.dumps(
            {
                "variant": args.variant,
                "browser": args.browser,
                "elapsed_s": round(time.monotonic() - t0, 2),
                "all_passed": report["all_passed"],
                "report_path": (
                    args.output / args.variant / args.browser / "report.json"
                ).as_posix(),
                "matrix_summary": {k: v["summary"] for k, v in report["matrix"].items()},
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
