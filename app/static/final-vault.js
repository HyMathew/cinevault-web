(() => {
  const rack = document.querySelector(".collector-rack");
  const dialog = document.querySelector(".vault-dialog");
  if (!rack || typeof dialog?.showModal !== "function" ||
      !CSS.supports("transform-style", "preserve-3d")) return;

  const model = dialog.querySelector(".vault-object");
  const heading = dialog.querySelector("#vault-case-title");
  const description = dialog.querySelector(".vault-face-description");
  const image = dialog.querySelector(".vault-front img");
  const monogram = dialog.querySelector(".vault-case-monogram");
  const editions = dialog.querySelector("[data-vault-editions]");
  const faces = [...dialog.querySelectorAll("[data-vault-side]")];
  let metadata, supports, hasPoster;

  function showFace(face) {
    model.dataset.vaultFace = face;
    for (const button of faces) {
      button.setAttribute("aria-pressed", String(button.dataset.vaultSide === face));
    }
    if (face === "front") {
      description.textContent = hasPoster ? "Recto avec l’affiche du film." : "Recto avec une couverture typographique CineVault.";
    } else if (face === "spine") {
      description.textContent = `Tranche. ${heading.textContent}. Supports déclarés : ${supports}.`;
    } else {
      description.textContent = `Dos éditorial CineVault. ${metadata}. Supports déclarés : ${supports}.`;
    }
  }

  rack.addEventListener("click", event => {
    const opener = event.target.closest("[data-vault-open]");
    if (!opener || dialog.open) return;
    const card = opener.closest(".collection-entry");
    const caseFace = card.querySelector(".collector-case");
    const film = card.querySelector("h2 a").textContent.trim();
    metadata = card.querySelector(".collector-film-meta").textContent.trim();
    supports = card.querySelector(".collector-format").textContent.trim();
    model.dataset.support = caseFace.dataset.support;
    if (caseFace.dataset.chroma) model.dataset.chroma = caseFace.dataset.chroma;
    else delete model.dataset.chroma;
    heading.textContent = film;
    for (const node of dialog.querySelectorAll("[data-vault-title]")) node.textContent = film;
    for (const node of dialog.querySelectorAll("[data-vault-support]")) node.textContent = supports;
    dialog.querySelector("[data-vault-meta]").textContent = metadata;
    editions.href = card.querySelector(".collector-utility a").href;
    const poster = caseFace.querySelector("img");
    const posterUrl = poster?.currentSrc || poster?.getAttribute("src");
    const source = posterUrl && new URL(posterUrl, location.href);
    hasPoster = !!source && source.origin === location.origin;
    monogram.textContent = Array.from(film)[0] || "";
    monogram.hidden = hasPoster;
    image.hidden = !hasPoster;
    if (hasPoster) image.src = source.href;
    showFace("front");
    // The native dialog restores the previously focused element. Touch activation
    // in WebKit can leave the opener unfocused.
    opener.focus({ preventScroll: true });
    dialog.showModal();
  });

  for (const button of faces) {
    button.addEventListener("click", () => showFace(button.dataset.vaultSide));
  }
  image.addEventListener("error", () => {
    if (!hasPoster) return;
    hasPoster = false;
    delete model.dataset.chroma;
    image.hidden = true;
    monogram.hidden = false;
    if (model.dataset.vaultFace === "front") showFace("front");
  });
  editions.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    image.hidden = true;
    image.removeAttribute("src");
  });
  for (const opener of rack.querySelectorAll("[data-vault-open]")) opener.hidden = false;
})();
