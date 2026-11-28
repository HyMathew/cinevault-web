(() => {
  const pending = new Map();
  document.addEventListener("submit", event => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.matches("[data-director-submit]") ||
        event.defaultPrevented) return;
    if (pending.has(form)) {
      event.preventDefault();
      return;
    }
    const submit = event.submitter;
    pending.set(form, submit);
    form.setAttribute("aria-busy", "true");
    submit?.setAttribute("aria-disabled", "true");
  });
  window.addEventListener("pageshow", () => {
    for (const [form, submit] of pending) {
      form.removeAttribute("aria-busy");
      submit?.removeAttribute("aria-disabled");
    }
    pending.clear();
  });
})();
