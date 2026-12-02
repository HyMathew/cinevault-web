(() => {
  const dialog = document.querySelector("[data-edition-inspection]");
  if (typeof dialog?.showModal !== "function") return;

  const inventory = dialog.closest("#editions");
  const choice = dialog.querySelector("#edition-case-choice");
  const title = dialog.querySelector("#edition-case-title");
  const stage = dialog.querySelector("[data-edition-stage]");
  const model = stage.querySelector(".vault-object");
  const scale = stage.querySelector("[data-zoom]");
  const status = dialog.querySelector("[data-case-status]");
  const mode = dialog.querySelector("[data-case-mode]");
  const link = dialog.querySelector("[data-case-exemplars]");
  const faceButtons = [...dialog.querySelectorAll("[data-case-face]")];
  const zoomButtons = [...dialog.querySelectorAll("[data-case-zoom]")];
  const fields = [...dialog.querySelectorAll("[data-case-field]")];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const volumeSupported = CSS.supports("transform-style", "preserve-3d");
  const angles = [-12, 90, 180];
  const zoomLevels = [100, 115, 130];
  let face = 0;
  let zoom = 0;
  let drag = null;
  let opener;
  let destination;
  let returnAnchor;

  function rotate(angle) {
    model.style.setProperty("--edition-case-angle", `${angle}deg`);
  }

  function showFace(index, announce = true) {
    face = Math.max(0, Math.min(angles.length - 1, index));
    model.dataset.vaultFace = faceButtons[face].dataset.caseFace;
    rotate(angles[face]);
    faceButtons.forEach((button, position) => {
      button.setAttribute("aria-pressed", String(position === face));
    });
    if (announce) status.textContent = faceButtons[face].textContent.trim();
  }

  function showZoom(index, announce = true) {
    zoom = Math.max(0, Math.min(zoomLevels.length - 1, index));
    const label = `${zoomLevels[zoom]} %`;
    scale.dataset.zoom = String(zoomLevels[zoom]);
    dialog.querySelector("[data-zoom-label]").textContent = label;
    zoomButtons[0].setAttribute("aria-disabled", String(zoom === 0));
    zoomButtons[2].setAttribute("aria-disabled", String(zoom === zoomLevels.length - 1));
    if (announce) status.textContent = `Zoom ${label}`;
  }

  function endDrag() {
    const pointer = drag?.id;
    drag = null;
    delete dialog.dataset.dragging;
    if (pointer !== undefined && stage.hasPointerCapture(pointer)) stage.releasePointerCapture(pointer);
  }

  function showMode(flat) {
    endDrag();
    dialog.dataset.mode = flat ? "flat" : "volume";
    mode.setAttribute("aria-pressed", String(flat));
    showFace(face, false);
  }

  function setEdition() {
    const option = choice.selectedOptions[0];
    title.textContent = option.textContent.trim();
    const values = { ...option.dataset, label: title.textContent };
    fields.forEach(node => { node.textContent = values[node.dataset.caseField]; });
    model.dataset.support = option.dataset.format;
    destination = document.getElementById(option.dataset.anchor);
    link.href = `#${option.dataset.anchor}`;
    endDrag();
    showFace(0, false);
    showZoom(0, false);
    status.textContent = "";
  }

  function loadPoster() {
    const template = stage.querySelector("[data-case-poster]");
    if (!template) return;
    const image = template.content.firstElementChild.cloneNode();
    image.draggable = false;
    image.addEventListener("error", () => image.remove(), { once: true });
    template.replaceWith(image);
  }

  function applyMotionPreference() {
    const moveFocus = document.activeElement === mode;
    mode.hidden = !volumeSupported || reduced.matches;
    showMode(mode.hidden);
    if (moveFocus && mode.hidden) faceButtons[face].focus();
  }

  inventory.addEventListener("click", event => {
    const trigger = event.target.closest("[data-open-edition-case]");
    if (!trigger || dialog.open) return;
    choice.value = trigger.dataset.openEditionCase;
    if (!choice.selectedOptions.length) return;
    opener = trigger;
    returnAnchor = null;
    applyMotionPreference();
    setEdition();
    dialog.showModal();
    title.focus();
    loadPoster();
  });
  choice.addEventListener("change", () => {
    setEdition();
    status.textContent = `${title.textContent} · Recto`;
  });
  faceButtons.forEach((button, index) => button.addEventListener("click", () => {
    endDrag();
    showFace(index);
  }));
  zoomButtons.forEach(button => button.addEventListener("click", () => {
    if (button.getAttribute("aria-disabled") === "true") return;
    const action = button.dataset.caseZoom;
    showZoom(action === "reset" ? 0 : zoom + Number(action));
  }));
  mode.addEventListener("click", () => {
    showMode(dialog.dataset.mode === "volume");
    status.textContent = mode.getAttribute("aria-pressed") === "true" ? "Vue à plat" : "Vue en volume";
  });
  reduced.addEventListener("change", applyMotionPreference);

  stage.addEventListener("pointerdown", event => {
    if (!event.isPrimary || event.button !== 0 || dialog.dataset.mode !== "volume") return;
    const current = new DOMMatrixReadOnly(getComputedStyle(model).transform);
    drag = {
      id: event.pointerId, x: event.clientX, y: event.clientY,
      angle: Math.atan2(current.m31, current.m11) * (180 / Math.PI), dx: 0,
    };
    stage.setPointerCapture(event.pointerId);
    dialog.dataset.dragging = "";
  });
  stage.addEventListener("pointermove", event => {
    if (drag?.id !== event.pointerId) return;
    drag.dx = event.clientX - drag.x;
    if (Math.abs(drag.dx) < Math.abs(event.clientY - drag.y)) return;
    rotate(Math.max(angles[0], Math.min(angles.at(-1), drag.angle - drag.dx * .6)));
  });
  stage.addEventListener("pointerup", event => {
    if (drag?.id !== event.pointerId) return;
    const horizontal = Math.abs(drag.dx) >= Math.max(38, Math.abs(event.clientY - drag.y));
    const next = horizontal ? face - Math.sign(drag.dx) : face;
    endDrag();
    showFace(next, horizontal);
  });
  for (const event of ["pointercancel", "lostpointercapture"]) {
    stage.addEventListener(event, signal => {
      if (drag?.id !== signal.pointerId) return;
      endDrag();
      showFace(face, false);
    });
  }

  link.addEventListener("click", event => {
    if (!destination || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    returnAnchor = destination;
    dialog.close();
  });
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    endDrag();
    (returnAnchor || opener)?.focus({ preventScroll: !returnAnchor });
  });
  for (const button of inventory.querySelectorAll("[data-open-edition-case]")) button.hidden = false;
})();
