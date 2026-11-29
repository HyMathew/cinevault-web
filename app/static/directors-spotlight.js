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
  let selection = 0;
  let animations = [];

  function stopMotion() {
    for (const animation of animations) animation.cancel();
    animations = [];
    stage.querySelector("[data-spotlight-outgoing]")?.remove();
  }

  async function select(id, url, animate = true) {
    const ticket = ++selection;
    const current = stage.firstElementChild;
    if (!panels.has(id) || current.dataset.spotlightPanel === id) return;
    const next = document.importNode(panels.get(id).content.firstElementChild, true);
    const frame = next.querySelector(".cinema-hero-frame img");
    if (frame) {
      frame.loading = "eager";
      try {
        await frame.decode();
      } catch {
        if (ticket === selection) {
          if (url) location.assign(url);
          else location.reload();
        }
        return;
      }
    }
    if (ticket !== selection) return;
    stopMotion();
    const outgoing = current.querySelector(".cinema-hero-frame img");
    const previousSurface = getComputedStyle(current).backgroundColor;
    const active = document.activeElement;
    if (current.contains(active)) {
      choices.find(choice => choice.dataset.spotlightChoice === id)?.focus();
    }
    stage.replaceChildren(next);
    for (const choice of choices) {
      if (choice.dataset.spotlightChoice === id) choice.setAttribute("aria-current", "true");
      else choice.removeAttribute("aria-current");
    }
    if (url) history.pushState(null, "", url);
    status.textContent = "Film à l’affiche : " + next.querySelector("h1").textContent.trim();
    if (!reduced.matches && animate && frame && outgoing?.complete && outgoing.naturalWidth) {
      outgoing.setAttribute("data-spotlight-outgoing", "");
      frame.before(outgoing);
      const options = {duration: 350, easing: "cubic-bezier(.21,.72,.27,1)"};
      const entry = frame.animate([{opacity: 0, transform: "scale(1.045)"}, {opacity: 1, transform: "scale(1)"}], options);
      const exit = outgoing.animate([{transform: "scale(1)"}, {transform: "scale(1.018)"}], options);
      const surface = next.animate([
        {backgroundColor: previousSurface},
        {backgroundColor: getComputedStyle(next).backgroundColor},
      ], options);
      entry.finished.then(() => outgoing.remove(), () => {});
      animations = [entry, exit, surface];
    }
  }

  for (const choice of choices) {
    choice.addEventListener("click", event => {
      if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey ||
          event.shiftKey || event.altKey) return;
      event.preventDefault();
      void select(choice.dataset.spotlightChoice, choice.href, event.detail !== 0);
    });
  }
  window.addEventListener("popstate", () => {
    const requested = new URL(location.href).searchParams.get("spotlight");
    const id = panels.has(requested) ? requested : choices[0].dataset.spotlightChoice;
    void select(id, null);
  });
  window.addEventListener("pagehide", stopMotion);
  reduced.addEventListener("change", () => { if (reduced.matches) stopMotion(); });
})();
