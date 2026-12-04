(() => {
  const dialog = document.querySelector(".overdrive-vault");
  const stage = dialog?.querySelector(".vault-stage");
  const hint = dialog?.querySelector(".overdrive-vault-gesture");
  if (!stage || !hint || !stage.setPointerCapture) return;
  const buttons = [...dialog.querySelectorAll("[data-vault-side]")];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let start = null;

  function reset() {
    start = null;
    stage.removeAttribute("data-overdrive-handling");
  }

  function setAvailability() {
    reset();
    hint.hidden = reduced.matches;
    stage.toggleAttribute("data-overdrive-grab", !reduced.matches);
  }

  stage.addEventListener("pointerdown", (event) => {
    if (reduced.matches || event.button !== 0 || !event.isPrimary) return;
    start = {id: event.pointerId, x: event.clientX, y: event.clientY};
    stage.setPointerCapture(event.pointerId);
    stage.setAttribute("data-overdrive-handling", "");
  });
  stage.addEventListener("pointerup", (event) => {
    if (start?.id !== event.pointerId) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    reset();
    if (Math.abs(dx) < 38 || Math.abs(dx) <= Math.abs(dy) * 1.4) return;
    const index = buttons.findIndex((button) => button.getAttribute("aria-pressed") === "true");
    if (index !== -1) buttons[(index + (dx < 0 ? 1 : 2)) % buttons.length]?.click();
  });
  stage.addEventListener("pointercancel", reset);
  stage.addEventListener("lostpointercapture", reset);
  dialog.addEventListener("close", reset);
  reduced.addEventListener("change", setAvailability);
  setAvailability();
})();
