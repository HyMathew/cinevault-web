"use strict";

const shellMenu = document.querySelector("[data-shell-menu]");
if (shellMenu) {
  const trigger = shellMenu.querySelector("summary");

  shellMenu.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !shellMenu.open || event.defaultPrevented) return;
    event.preventDefault();
    shellMenu.open = false;
    trigger.focus({ preventScroll: true });
  });

  document.addEventListener("click", (event) => {
    if (shellMenu.open && !shellMenu.contains(event.target)) shellMenu.open = false;
  });

  document.addEventListener("focusin", (event) => {
    if (shellMenu.open && !shellMenu.contains(event.target)) shellMenu.open = false;
  });
}
