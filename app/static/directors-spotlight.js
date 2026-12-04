(() => {
  const player = document.querySelector("[data-spotlight]");
  if (!player) return;
  const stage = player.querySelector("[data-spotlight-stage]");
  const slate = player.querySelector("[data-spotlight-slate]");
  const choices = [...player.querySelectorAll("[data-spotlight-choice]")];
  if (choices.length < 2) return;
  const status = player.querySelector("[data-spotlight-status]");
  const panels = new Map(
    [...player.querySelectorAll("[data-spotlight-template]")]
      .map(template => [template.dataset.spotlightTemplate, template])
  );
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const easing = "cubic-bezier(.25,.68,.18,1)";
  const animations = new Set();
  let failedStill = null;
  let suspended = false;
  const masks = globalThis.CSS?.supports("clip-path", "inset(0 50% 0 50%)");

  function isCurrent(panel) {
    return !suspended && player.isConnected && stage.firstElementChild === panel;
  }

  function stopMotion() {
    for (const animation of animations) animation.cancel();
    animations.clear();
    stage.querySelector("[data-spotlight-outgoing]")?.remove();
    stage.querySelector("[data-overdrive-decoding]")?.removeAttribute("data-overdrive-decoding");
  }

  function play(element, from, duration, delay = 0, to = {opacity: 1, transform: "none"}) {
    if (!element?.animate) return null;
    const animation = element.animate(
      [from, to],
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
      frame.removeAttribute("data-overdrive-decoding");
      outgoing?.remove();
      if (!isCurrent(panel)) return;
      frame.hidden = true;
      panel.querySelector("[data-spotlight-media-fallback]").hidden = false;
      failedStill = {panel, frame, queued: false, attempt: null};
      return;
    }
    frame.removeAttribute("data-overdrive-decoding");
    if (!isCurrent(panel) || !animate || reduced.matches || document.hidden) {
      outgoing?.remove();
      return;
    }
    const reveal = masks && outgoing?.isConnected
      ? play(frame, {clipPath: "inset(0 48% 0 48%)", transform: "scale(1.08)"}, 620, 0,
        {clipPath: "inset(0)", transform: "none"})
      : play(frame, {opacity: outgoing?.isConnected ? 0 : .65, transform: "scale(1.026)"}, 310);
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

    const previous = current.querySelector(".cinema-hero-frame img:not([data-spotlight-outgoing])");
    const retained = current.querySelector("[data-spotlight-outgoing]");
    const visibleFrame = previous?.complete && previous.naturalWidth && !previous.hidden ? previous : retained;
    stopMotion();
    failedStill = null;
    const template = panels.get(id).content;
    const next = document.importNode(template.firstElementChild, true);
    const notes = document.importNode(template.lastElementChild, true);
    const frame = next.querySelector(".cinema-hero-frame img");
    if (frame) {
      frame.loading = "eager";
      frame.fetchPriority = "high";
    }
    const restoreFocus = current.contains(document.activeElement) || slate.contains(document.activeElement);
    stage.replaceChildren(next);
    slate.replaceChildren(notes);
    for (const choice of choices) {
      if (choice.dataset.spotlightChoice === id) choice.setAttribute("aria-current", "true");
      else choice.removeAttribute("aria-current");
    }
    if (restoreFocus) choices.find(choice => choice.dataset.spotlightChoice === id)?.focus();
    if (url) history.pushState(null, "", url);
    status.textContent = "Film à l’affiche : " + next.querySelector("h1").textContent.trim();

    const withMotion = animate && !reduced.matches && !document.hidden;
    if (withMotion) {
      play(next.querySelector(".spotlight-title h1"), {opacity: .68, transform: "translateX(.14em)"}, 420);
      play(next.querySelector(".spotlight-title .cinema-metadata"), {opacity: .78, transform: "translateX(5px)"}, 220, 48);
      if (!frame) {
        play(next.querySelector(".cinema-feature-poster"), {opacity: .7, transform: "translateX(1.1rem)"}, 420);
      }
    }
    if (frame) {
      // Retain the last decoded projection while the new image loads.
      // It is decorative, removed on cancellation, and never intercepts input.
      const outgoing = withMotion ? visibleFrame : null;
      if (outgoing) {
        outgoing.removeAttribute("data-spotlight-entrance");
        outgoing.setAttribute("data-spotlight-outgoing", "");
        outgoing.setAttribute("aria-hidden", "true");
        frame.setAttribute("data-overdrive-decoding", "");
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
