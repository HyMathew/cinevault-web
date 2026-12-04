(() => {
  const catalogue = document.querySelector("[data-director-catalogue]")?.dataset.directorCatalogue;
  if (!catalogue) return;

  const originAnchor = "[data-auteur-gallery-detail]";
  let sourcePrint = null;
  document.addEventListener("click", event => {
    const link = event.target.closest(originAnchor);
    sourcePrint = link?.closest("[data-auteur-gallery-panel]")?.querySelector("[data-director-poster] img");
  });

  function nominate(transition, counterpart) {
    if (!transition) return;
    // The browser can cancel an opted-in navigation before the destination is ready.
    transition.ready.catch(() => {});
    transition.updateCallbackDone.catch(() => {});
    transition.finished.catch(() => {});
    const here = new URL(location.href);
    const other = counterpart && new URL(counterpart, here);
    if (!other || other.origin !== here.origin ||
        matchMedia("(prefers-reduced-motion: reduce)").matches) {
      transition.skipTransition();
      return;
    }
    const outgoingCatalogue = here.pathname === catalogue;
    const incomingCatalogue = other.pathname === catalogue;
    if (outgoingCatalogue === incomingCatalogue) {
      transition.skipTransition();
      return;
    }
    const detail = outgoingCatalogue ? other.pathname : here.pathname;
    const id = detail.startsWith(catalogue + "/") && detail.slice(catalogue.length + 1);
    if (!id || !/^[a-zA-Z0-9-]+$/.test(id)) {
      transition.skipTransition();
      return;
    }
    const selector = `[data-director-poster="${CSS.escape(id)}"] img`;
    const images = [...document.querySelectorAll(selector)];
    const order = outgoingCatalogue && sourcePrint?.matches(selector)
      ? [sourcePrint, ...images]
      : images.reverse();
    const image = order.find(poster => poster.complete && poster.naturalWidth && poster.getClientRects().length);
    if (!image) {
      transition.skipTransition();
      return;
    }
    image.setAttribute("data-director-active", "");
    const clear = () => image.removeAttribute("data-director-active");
    transition.finished.then(clear, clear);
  }

  window.addEventListener("pageswap", event => {
    nominate(event.viewTransition, event.activation?.entry?.url);
  });
  window.addEventListener("pagereveal", event => {
    nominate(event.viewTransition, window.navigation?.activation?.from?.url);
  });
})();
