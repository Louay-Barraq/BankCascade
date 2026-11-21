// "Résultats": the static experiment on Test, the System 2 comparison and (when run) the rounds.
import { h, pct, ms, usd, barChart, lineChart, metricTile, css } from "./util.js";

export const SYSTEM_FR = {
  "A": "TF-IDF (référence simple)",
  "A'": "Modèle rapide seul (DistilBERT)",
  "B'": "LLM seul — 5 propositions",
  "B": "LLM seul — 77 intentions",
  "C": "Cascade — escalade aléatoire",
  "D": "Cascade — confiance brute",
  "E": "Cascade calibrée — auto-confiance",
  "E'": "Cascade calibrée — accord",
  "E''": "Cascade calibrée — fusion",
  "E'''": "Cascade calibrée — fusion + 5 % conseiller",
};
export const code = (name) => name.split(" ")[0];
const isOurs = (name) => code(name).startsWith("E");
const isSub = (name) => name.includes("[B subsample]");

export function renderResults(root, state) {
  const R = state.results, M = state.meta;
  if (!R) { root.append(h("p", {}, "Pas de résultats exportés.")); return; }
  const all = R.systems.filter((r) => !isSub(r.system));
  const by = Object.fromEntries(all.map((r) => [code(r.system), r]));
  const cascades = all.filter((r) => isOurs(r.system));
  const best = cascades.reduce((a, b) => (b.accuracy_deferred_wrong > a.accuracy_deferred_wrong ? b : a), cascades[0]);
  const aPrime = by["A'"];

  root.append(h("div", { class: "page-head" }, h("h1", {}, "Résultats"),
    h("p", {}, `Jeu de test officiel (3 080 messages ; LLM seul sur un sous-échantillon stratifié de 770). Tous les seuils et règles ont été fixés sur la Calibration ; le test ne sert qu'à mesurer. Run : ${M.static_run}.`)));

  root.append(h("div", { class: "grid grid-4" },
    metricTile("Modèle rapide seul", pct(aPrime.accuracy_deferred_wrong), "précision, 0 % escaladé"),
    metricTile("Meilleure cascade", pct(best.accuracy_deferred_wrong), SYSTEM_FR[code(best.system)].replace("Cascade calibrée — ", ""), best.accuracy_deferred_wrong > aPrime.accuracy_deferred_wrong),
    metricTile("Économie vs LLM seul", by.B && by.E ? pct(1 - by.E.cost_per_1k_usd / by.B.cost_per_1k_usd, 0) : "—", "coût estimé / 1 000 messages", true),
    metricTile("Latence moyenne", ms(by.E ? by.E.latency_mean_ms : null), by.B ? `LLM seul : ${ms(by.B.latency_mean_ms)}` : null, true)));

  // chart 1 — accuracy (deferred = wrong)
  const order = ["A'", "E''", "E'''", "E", "E'", "D", "C", "B'", "B", "A"].filter((c) => by[c]);
  const accRows = order.map((c) => ({ label: SYSTEM_FR[c], value: by[c].accuracy_deferred_wrong, highlight: c.startsWith("E") }));
  const minAcc = Math.floor(Math.min(...accRows.map((r) => r.value)) * 20) / 20;
  const c1 = h("div", { class: "card chart" }, barChart({ rows: accRows, min: Math.min(0.6, minAcc), max: 1, title: "Précision (message transmis = erreur)", labelW: 290 }),
    h("p", { class: "muted", style: "font:var(--text-small)" }, "Axe à partir de 60 %. Un message transmis à un conseiller compte comme une erreur ici."));

  // chart 2 — route shares
  const shareRows = ["E''", "E'''", "E", "E'", "C"].filter((c) => by[c]).map((c) => {
    const r = by[c]; const human = r.deferral_rate; const llm = r.escalation_rate - human; const s1 = r.s1_coverage;
    return h("div", { style: "margin-bottom:var(--space-3)" },
      h("div", { class: "row", style: "justify-content:space-between;font:var(--text-small)" }, h("span", {}, SYSTEM_FR[c]), h("span", { class: "muted tabular" }, `précision sur décidés ${pct(r.accuracy_decided)}`)),
      h("div", { class: "routebar" },
        h("div", { style: `flex-basis:${s1 * 100}%;background:${css("--route-s1")}` }, pct(s1, 0)),
        h("div", { style: `flex-basis:${llm * 100}%;background:${css("--route-llm")}` }, llm > 0.06 ? pct(llm, 0) : ""),
        h("div", { style: `flex-basis:${human * 100}%;background:${css("--route-human")}` }, human > 0.04 ? pct(human, 0) : "")));
  });
  const c2 = h("div", { class: "card" }, h("h3", {}, "Qui décide ?"), ...shareRows,
    h("div", { class: "legend-inline" }, ...[["--route-s1", "Modèle rapide"], ["--route-llm", "LLM"], ["--route-human", "Conseiller"]].map(([v, l]) => h("span", {}, h("i", { style: `background:${css(v)}` }), l))));

  // chart 3 — risk-coverage of S1 (sweep)
  let c3 = null;
  if (R.sweep) {
    const pts = R.sweep.escalation.map((e, i) => [e, R.sweep.accuracy[i]]).filter((p) => p[0] <= 0.6);
    const iTau = R.sweep.tau.reduce((bi, t, i) => (Math.abs(t - M.tau) < Math.abs(R.sweep.tau[bi] - M.tau) ? i : bi), 0);
    c3 = h("div", { class: "card chart" }, lineChart({
      series: [{ points: pts, color: css("--route-s1"), width: 2.5 }],
      marks: [{ x: R.sweep.escalation[iTau], y: R.sweep.accuracy[iTau], color: css("--accent"), label: `τ = ${pct(M.tau)} → ${pct(R.sweep.escalation[iTau], 0)} escaladés` }],
      xr: [0, 0.6], yr: [0.9, 1], xlabel: "Part des messages escaladés", ylabel: "Précision sur ce qu'il garde (dès 90 %)",
      title: "Plus on escalade, plus le modèle rapide est sûr de ce qu'il garde",
    }));
  }

  // chart 4 — System 2 candidates
  let c4 = null;
  if (R.probes && R.probes.length) {
    const nice = (p) => `${p.model.replace(":instruct", "").replace("-instruct", "")}${p.prompt ? ` · ${p.prompt}` : ""}`;
    const rows = R.probes.map((p) => ({ label: nice(p), value: p.llm_accuracy, highlight: p.model === M.s2_model && (!p.prompt || p.prompt === M.prompt_version), note: p.latency_ms ? ms(p.latency_ms) : "" }))
      .sort((a, b) => b.value - a.value);
    c4 = h("div", { class: "card chart" }, barChart({ rows, min: 0.4, max: 0.7, title: "LLM candidats sur les 375 messages escaladés (Calibration)", labelW: 260 }),
      h("p", { class: "muted", style: "font:var(--text-small)" }, `Barre à battre fixée d'avance : 61,4 % (prompt v2 + 3 points). Le modèle rapide fait ${pct(R.probes[0].s1_accuracy)} sur ces mêmes messages. Axe à partir de 40 %.`));
  }

  root.append(h("div", { class: "grid grid-2", style: "margin-top:var(--space-6)" }, c1, c2));
  root.append(h("div", { class: "grid grid-2", style: "margin-top:var(--space-6)" }, c3, c4));

  // rounds
  if (R.rounds && R.rounds.length) {
    const last = R.rounds[R.rounds.length - 1], first = R.rounds[0];
    const rows = R.rounds.map((r) => {
      const human = r.deferral_rate, llm = Math.max(0, r.escalation_rate - human), s1 = r.s1_coverage;
      return h("div", { style: "display:grid;grid-template-columns:80px 1fr 230px;gap:var(--space-3);align-items:center;margin-bottom:var(--space-2)" },
        h("b", {}, `Tour ${r.round}`),
        h("div", { class: "routebar", style: "margin:0" },
          h("div", { style: `flex-basis:${s1 * 100}%;background:${css("--route-s1")}` }, pct(s1, 0)),
          h("div", { style: `flex-basis:${llm * 100}%;background:${css("--route-llm")}` }, llm > 0.06 ? pct(llm, 0) : ""),
          h("div", { style: `flex-basis:${human * 100}%;background:${css("--route-human")}` }, human > 0.04 ? pct(human, 0) : "")),
        h("span", { class: "tabular", style: "font:var(--text-small)" }, h("b", {}, pct(r.cascade_accuracy_deferred_wrong)), ` cascade · S1 ${pct(r.s1_accuracy)}`));
    });
    const keys = ["round", "train_size", "selected_cum", "llm_label_noise", "tau", "s1_accuracy", "s1_coverage_at_target_acc", "escalation_rate", "deferral_rate", "cascade_accuracy_decided", "cascade_accuracy_deferred_wrong"];
    const KFR = { round: "Tour", train_size: "Exemples d'entraînement", selected_cum: "Cas ajoutés", llm_label_noise: "Étiquettes LLM fausses", tau: "τ", s1_accuracy: "Précision S1", s1_coverage_at_target_acc: "Couverture S1 à précision fixe", escalation_rate: "Escaladé", deferral_rate: "Conseiller", cascade_accuracy_decided: "Précision (décidés)", cascade_accuracy_deferred_wrong: "Précision (transmis = erreur)" };
    root.append(h("div", { class: "grid grid-4", style: "margin-top:var(--space-6)" },
      metricTile("Précision du modèle rapide", pct(last.s1_accuracy), `tour 0 : ${pct(first.s1_accuracy)}`, last.s1_accuracy > first.s1_accuracy),
      metricTile("Couverture à précision fixe", pct(last.s1_coverage_at_target_acc), `tour 0 : ${pct(first.s1_coverage_at_target_acc)}`, last.s1_coverage_at_target_acc > first.s1_coverage_at_target_acc),
      metricTile("Cas ajoutés par le LLM", String(last.selected_cum), `${pct(last.llm_label_noise, 0)} d'étiquettes fausses`),
      metricTile("Cascade (transmis = erreur)", pct(last.cascade_accuracy_deferred_wrong), `tour 0 : ${pct(first.cascade_accuracy_deferred_wrong)}`, last.cascade_accuracy_deferred_wrong > first.cascade_accuracy_deferred_wrong)));
    root.append(h("div", { class: "card", style: "margin-top:var(--space-6)" }, h("h3", {}, "Apprentissage actif assisté par LLM — qui décide, tour après tour"), ...rows,
      h("div", { class: "legend-inline" }, ...[["--route-s1", "Modèle rapide"], ["--route-llm", "LLM"], ["--route-human", "Conseiller"]].map(([v, l]) => h("span", {}, h("i", { style: `background:${css(v)}` }), l))),
      h("details", { style: "margin-top:var(--space-4)" }, h("summary", { class: "muted", style: "cursor:pointer;font:var(--text-small)" }, "Tableau détaillé"),
        h("div", { style: "overflow-x:auto" }, h("table", { class: "cmp" }, h("thead", {}, h("tr", {}, keys.map((k) => h("th", { class: "n" }, KFR[k])))),
          h("tbody", {}, R.rounds.map((r) => h("tr", {}, keys.map((k) => h("td", { class: "n" }, typeof r[k] === "number" && r[k] <= 1 && !Number.isInteger(r[k]) ? pct(r[k]) : r[k]))))))))));
  } else {
    root.append(h("div", { class: "callout", style: "margin-top:var(--space-6)" }, h("b", { class: "label" }, "Boucle d'apprentissage"), "Les rounds (apprentissage actif assisté par LLM) ne sont pas encore exportés."));
  }

  // full table
  const cols = [["accuracy_decided", "Précision (décidés)", pct], ["accuracy_deferred_wrong", "Précision (transmis = erreur)", pct], ["s1_coverage", "Décidé par S1", pct],
    ["escalation_rate", "Escaladé", pct], ["deferral_rate", "Conseiller", pct], ["cost_per_1k_usd", "Coût / 1 000 msgs", usd], ["latency_mean_ms", "Latence moy.", ms]];
  root.append(h("div", { class: "card", style: "margin-top:var(--space-6);overflow-x:auto" }, h("h3", {}, "Tableau complet"),
    h("table", { class: "cmp" }, h("thead", {}, h("tr", {}, h("th", {}, "Système"), cols.map(([, l]) => h("th", { class: "n" }, l)))),
      h("tbody", {}, R.systems.map((r) => h("tr", { class: isOurs(r.system) && !isSub(r.system) ? "ours" : "" },
        h("td", {}, (SYSTEM_FR[code(r.system)] || r.system) + (isSub(r.system) ? " · sous-échantillon 770" : "")),
        cols.map(([k, , f]) => h("td", { class: "n" }, f(r[k])))))))));
}
