const themeSwitch = document.querySelector(".gallery-themes");
const themes = [...themeSwitch.querySelectorAll("button")];
const contexts = themes.map((button) => button.dataset.context);
const contextExamples = document.querySelectorAll("[data-gallery-context]");
themeSwitch.hidden = false;

themes.forEach((theme) => {
  theme.addEventListener("click", () => {
    document.body.classList.remove(...contexts);
    document.body.classList.add(theme.dataset.context);
    contextExamples.forEach((example) => {
      example.hidden = example.dataset.galleryContext !== theme.dataset.context;
    });
    themes.forEach((button) => {
      const selected = button === theme;
      button.setAttribute("aria-pressed", String(selected));
      button.classList.toggle("primary", selected);
      button.classList.toggle("secondary", !selected);
    });
  });
});

document.querySelector(".gallery-exercises").hidden = false;
document.querySelector(".gallery-fallback").hidden = true;
const search = document.querySelector("[data-filter-demo]");
const query = search.querySelector("input");
const searchError = search.querySelector(".field-error");
const searchOutcome = search.querySelector("[data-search-outcome]");
const sampleTitle = "Les dernières lumières de l’atelier et le voyage des bobines dans le quartier du port";

search.addEventListener("submit", (event) => {
  event.preventDefault();
  const term = query.value.trim().toLocaleLowerCase("fr");
  const invalid = term.length < 2;
  searchError.hidden = !invalid;
  if (invalid) {
    query.setAttribute("aria-invalid", "true");
    searchError.textContent = "Saisissez au moins deux caractères.";
    searchOutcome.textContent = "";
    query.focus();
    return;
  }
  query.removeAttribute("aria-invalid");
  const found = sampleTitle.toLocaleLowerCase("fr").includes(term) || "cv-0042".includes(term);
  searchOutcome.textContent = found
    ? `Une notice correspond. ${sampleTitle}.`
    : "Aucune notice. Modifiez ou effacez la recherche.";
});

search.addEventListener("reset", () => {
  query.removeAttribute("aria-invalid");
  searchError.hidden = true;
  searchOutcome.textContent = "Filtres effacés.";
  query.focus();
});

const panel = document.querySelector("[data-detail-demo]");
const launches = [...panel.querySelectorAll("[data-simulate]")];
const cancel = panel.querySelector("[data-cancel]");
const outcome = panel.querySelector("[data-detail-outcome]");
const content = panel.querySelector(".gallery-copy-details");
const detail = content.querySelector("dl");
let pending = null;
let launch = null;

function resetPending() {
  window.clearTimeout(pending);
  pending = null;
  content.removeAttribute("aria-busy");
  for (const button of launches) {
    button.removeAttribute("aria-disabled");
  }
  cancel.hidden = true;
}

function begin(button) {
  if (pending !== null) return;
  launch = button;
  const result = button.dataset.simulate;
  for (const control of launches) {
    control.setAttribute("aria-disabled", "true");
  }
  content.setAttribute("aria-busy", "true");
  cancel.hidden = false;
  detail.hidden = true;
  outcome.textContent = "Chargement de l’exemplaire…";
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  pending = window.setTimeout(() => {
    const cancelHadFocus = document.activeElement === cancel;
    resetPending();
    if (cancelHadFocus) button.focus();
    detail.hidden = result !== "success";
    outcome.textContent = result === "success"
      ? "Exemplaire chargé."
      : "Le dossier est indisponible. Réessayez avec « Consulter l’exemplaire ».";
  }, reduced ? 160 : 420);
}

launches.forEach((button) => button.addEventListener("click", () => begin(button)));
cancel.addEventListener("click", () => {
  resetPending();
  launch.focus();
  outcome.textContent = "Chargement annulé.";
});
