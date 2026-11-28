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
  let selection = 0;
  let animation;

  async function select(id, url) {
    const ticket = ++selection;
    const current = stage.firstElementChild;
    if (!panels.has(id) || current.dataset.spotlightPanel === id) return;
    const next = document.importNode(panels.get(id).content.firstElementChild, true);
    const frame = next.querySelector(".cinema-hero-frame img");
    if (frame) {
      frame.loading = "eager";
      // Resolve responsive candidates at the intended viewport size before the swap.
      frame.sizes = Math.ceil(stage.getBoundingClientRect().width) + "px";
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
    animation?.cancel();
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
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      animation = next.animate(
        [{ opacity: .48, transform: "translateY(5px)" }, { opacity: 1, transform: "translateY(0)" }],
        { duration: 260, easing: "cubic-bezier(.22,.70,.32,1)" }
      );
    }
  }

  for (const choice of choices) {
    choice.addEventListener("click", event => {
      if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey ||
          event.shiftKey || event.altKey) return;
      event.preventDefault();
      void select(choice.dataset.spotlightChoice, choice.href);
    });
  }
  window.addEventListener("popstate", () => {
    const requested = new URL(location.href).searchParams.get("spotlight");
    const id = panels.has(requested) ? requested : choices[0].dataset.spotlightChoice;
    void select(id, null);
  });
})();
