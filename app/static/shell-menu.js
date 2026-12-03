"use strict";

const shellMenu = document.querySelector("[data-shell-menu]");
if (shellMenu) {
  const trigger = shellMenu.querySelector("summary");
  const destinations = shellMenu.querySelector(".shell-menu-panel--account .shell-menu-scroll");

  destinations?.addEventListener("focusin", event => {
    if (destinations.scrollHeight <= destinations.clientHeight) return;
    const region = destinations.getBoundingClientRect();
    const item = event.target.getBoundingClientRect();
    if (item.top < region.top) destinations.scrollTop += item.top - region.top;
    else if (item.bottom > region.bottom) destinations.scrollTop += item.bottom - region.bottom;
  });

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
