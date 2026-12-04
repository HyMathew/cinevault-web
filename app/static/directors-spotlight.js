(() => {
  const player = document.querySelector("[data-spotlight]");
  if (!player) return;
  const stage = player.querySelector("[data-spotlight-stage]");
  const choices = [...player.querySelectorAll("[data-spotlight-choice]")];
  if (choices.length < 2) return;
  const status = player.querySelector("[data-spotlight-status]");
  const panels = new Map(
    [...player.querySelectorAll("[data-spotlight-template]")]
      .map(template => [template.dataset.spotlightTemplate, template])
  );
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const easing = "cubic-bezier(.21,.72,.27,1)";
  const animations = new Set();
  let failedStill = null;
  let suspended = false;

  function isCurrent(panel) {
    return !suspended && player.isConnected && stage.firstElementChild === panel;
  }

  function stopMotion() {
    for (const animation of animations) animation.cancel();
    animations.clear();
    stage.querySelector("[data-spotlight-outgoing]")?.remove();
  }

  function play(element, from, duration, delay = 0) {
    if (!element?.animate) return null;
    const animation = element.animate(
      [from, {opacity: 1, transform: "none"}],
      {duration, delay, easing, fill: "backwards"},
    );
    animations.add(animation);
    const release = () => animations.delete(animation);
    animation.finished.then(release, release);
    return animation;
  }

  async function showStill(panel, frame, outgoing, animate) {
    try {
      await frame.decode();
    } catch {
      outgoing?.remove();
      if (!isCurrent(panel)) return;
      frame.hidden = true;
      panel.querySelector("[data-spotlight-media-fallback]").hidden = false;
      failedStill = {panel, frame, queued: false, attempt: null};
      return;
    }
    if (!isCurrent(panel) || !animate || reduced.matches || document.hidden) {
      outgoing?.remove();
      return;
    }
    const reveal = play(frame, {opacity: outgoing?.isConnected ? 0 : .65, transform: "scale(1.026)"}, 310);
    if (outgoing) {
      const release = () => outgoing.remove();
      if (reveal) reveal.finished.then(release, release);
      else release();
    }
  }

  async function recoverStill() {
    const failed = failedStill;
    if (!failed?.queued || failed.attempt || !isCurrent(failed.panel) ||
        document.hidden || !navigator.onLine) return;
    failed.queued = false;
    const attempt = Symbol();
    failed.attempt = attempt;
    const replacement = failed.frame.cloneNode(false);
    replacement.hidden = false;
    try {
      await replacement.decode();
    } catch {
      if (failed.attempt === attempt) failed.attempt = null;
      return;
    }
    if (failedStill !== failed || failed.attempt !== attempt || !isCurrent(failed.panel)) return;
    failedStill = null;
    failed.frame.replaceWith(replacement);
    failed.panel.querySelector("[data-spotlight-media-fallback]").hidden = true;
    if (!reduced.matches && !document.hidden) play(replacement, {opacity: .55}, 220);
  }

  function cancelRecovery() {
    if (!failedStill) return;
    failedStill.queued = false;
    failedStill.attempt = null;
  }

  function select(id, url, animate = true) {
    const current = stage.firstElementChild;
    if (!panels.has(id) || current.dataset.spotlightPanel === id) return;

    const previous = current.querySelector(".cinema-hero-frame img");
    stopMotion();
    failedStill = null;
    const next = document.importNode(panels.get(id).content.firstElementChild, true);
    const frame = next.querySelector(".cinema-hero-frame img");
    if (frame) {
      frame.loading = "eager";
      frame.fetchPriority = "high";
    }
    const active = document.activeElement;
    stage.replaceChildren(next);
    for (const choice of choices) {
      if (choice.dataset.spotlightChoice === id) choice.setAttribute("aria-current", "true");
      else choice.removeAttribute("aria-current");
    }
    if (current.contains(active)) choices.find(choice => choice.dataset.spotlightChoice === id)?.focus();
    if (url) history.pushState(null, "", url);
    status.textContent = "Film à l’affiche : " + next.querySelector("h1").textContent.trim();

    const withMotion = animate && !reduced.matches && !document.hidden;
    if (withMotion) {
      play(next.querySelector(".spotlight-title h1"), {opacity: .84, transform: "translateY(5px)"}, 200);
      play(next.querySelector(".spotlight-title .cinema-metadata"), {opacity: .82, transform: "translateY(3px)"}, 170, 38);
      play(next.querySelector(".spotlight-note .actions"), {opacity: .9, transform: "translateY(2px)"}, 160, 67);
    }
    if (frame) {
      // Retain the last decoded projection while the new image loads.
      // It is decorative, removed on cancellation, and never intercepts input.
      const outgoing = withMotion && previous?.complete && previous.naturalWidth && !previous.hidden
        ? previous
        : null;
      if (outgoing) {
        outgoing.removeAttribute("data-spotlight-entrance");
        outgoing.setAttribute("data-spotlight-outgoing", "");
        outgoing.setAttribute("aria-hidden", "true");
        frame.before(outgoing);
      }
      void showStill(next, frame, outgoing, withMotion);
    }
  }

  for (const choice of choices) {
    choice.addEventListener("click", event => {
      if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey ||
          event.shiftKey || event.altKey) return;
      event.preventDefault();
      select(choice.dataset.spotlightChoice, choice.href, event.detail !== 0);
    });
  }
  window.addEventListener("popstate", () => {
    const requested = new URL(location.href).searchParams.get("spotlight");
    const id = panels.has(requested) ? requested : choices[0].dataset.spotlightChoice;
    select(id, null);
  });
  window.addEventListener("online", () => {
    if (!failedStill) return;
    failedStill.queued = true;
    void recoverStill();
  });
  window.addEventListener("offline", cancelRecovery);
  window.addEventListener("pagehide", () => {
    suspended = true;
    cancelRecovery();
    stopMotion();
  });
  window.addEventListener("pageshow", () => { suspended = false; });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopMotion();
    else void recoverStill();
  });
  reduced.addEventListener("change", () => { if (reduced.matches) stopMotion(); });

  const initialPanel = stage.firstElementChild;
  const initialFrame = initialPanel.querySelector(".cinema-hero-frame img");
  if (initialFrame && !(initialFrame.complete && initialFrame.naturalWidth)) {
    void showStill(initialPanel, initialFrame, null, false);
  }
})();
