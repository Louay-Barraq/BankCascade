// BankCascade web app — router and shared data. Pages render lazily on first visit.
import { renderJourney } from "./journey.js";
import { renderResults } from "./results.js";
import { renderLab } from "./lab.js";
import { renderMethod } from "./method.js";

const PAGES = { parcours: renderJourney, resultats: renderResults, labo: renderLab, methode: renderMethod };
const rendered = new Set();

async function loadJSON(path) {
  try {
    const r = await fetch(path, { cache: "no-store" });
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

export const state = {
  meta: null, results: null, lab: null, examples: [], live: false,
};

async function boot() {
  const [meta, results, lab, examples, health] = await Promise.all([
    loadJSON("data/meta.json"), loadJSON("data/results.json"), loadJSON("data/lab.json"),
    loadJSON("data/examples.json"), loadJSON("/api/health"),
  ]);
  Object.assign(state, { meta, results, lab, examples: examples || [], live: Boolean(health && health.live) });
  window.addEventListener("hashchange", route);
  route();
}

function route() {
  const page = (location.hash.replace("#", "") || "parcours").split("?")[0];
  const name = PAGES[page] ? page : "parcours";
  document.querySelectorAll(".page").forEach((s) => (s.hidden = s.id !== `page-${name}`));
  document.querySelectorAll(".tabs a").forEach((a) => a.classList.toggle("active", a.dataset.page === name));
  if (!rendered.has(name)) {
    rendered.add(name);
    PAGES[name](document.getElementById(`page-${name}`), state);
  }
}

boot();
