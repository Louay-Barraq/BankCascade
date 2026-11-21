// "Laboratoire": replay the cascade on the 770 Test messages where every message has an LLM
// answer (baseline B′), for any τ, trust rule, fusion weight and human budget — in the browser.
import { h, pct, ms, usd, lineChart, metricTile, css } from "./util.js";

const RULE_FR = { self_confidence: "Auto-confiance", agreement: "Accord", fusion: "Fusion" };

export function simulate(lab, { tau, rule, w, budget }) {
  const n = lab.gold.length;
  const label = new Array(n), route = new Array(n), score = new Array(n).fill(Infinity);
  let llmLatency = 0, escalated = 0;
  for (let i = 0; i < n; i++) {
    const top = lab.s1_topk[i], probs = lab.s1_probs[i], conf = probs[0], llm = lab.llm[i];
    if (conf >= tau) { label[i] = top[0]; route[i] = "s1"; continue; }
    escalated++; llmLatency += lab.llm_latency_ms[i] || 0;
    if (rule === "self_confidence") {
      const ok = llm != null && lab.llm_trusted[i];
      label[i] = ok ? llm : null; route[i] = ok ? "llm" : "human";
    } else if (rule === "agreement") {
      const ok = llm != null && llm === top[0];
      label[i] = ok ? llm : null; route[i] = ok ? "llm" : "human";
    } else {
      const j = llm == null ? -1 : top.indexOf(llm);
      let lab_ = top[0], sc = conf;
      if (j >= 0) {
        if (llm === top[0]) sc = conf + w;
        else if (probs[j] + w > conf) { lab_ = llm; sc = probs[j] + w; }
      }
      label[i] = lab_; route[i] = "llm"; score[i] = sc;
    }
  }
  if (rule === "fusion" && budget > 0) { // the lowest fusion scores go to a human, up to the budget
    const k = Math.min(escalated, Math.round(budget * n));
    const idx = [...Array(n).keys()].filter((i) => route[i] === "llm").sort((a, b) => score[a] - score[b]).slice(0, k);
    for (const i of idx) { label[i] = null; route[i] = "human"; }
  }
  let dec = 0, right = 0, s1 = 0, hum = 0;
  for (let i = 0; i < n; i++) {
    if (route[i] === "s1") s1++;
    if (route[i] === "human") { hum++; continue; }
    dec++; if (label[i] === lab.gold[i]) right++;
  }
  return {
    accDecided: dec ? right / dec : NaN, accAll: right / n, s1: s1 / n, human: hum / n, llm: (n - s1 - hum) / n,
    escalation: escalated / n, latency: 75 + (escalated ? (llmLatency / escalated) * (escalated / n) : 0),
  };
}

export function renderLab(root, state) {
  const lab = state.lab, M = state.meta;
  if (!lab) { root.append(h("p", {}, "Données du laboratoire absentes (export-web-data).")); return; }
  const p = { tau: M.tau, rule: "fusion", w: M.fusion_weight, budget: 0 };
  const costPerLLM = 0.000111; // B′ estimate per escalated message (USD), see Résultats

  const out = h("output"), outW = h("output"), outB = h("output");
  const tau = h("input", { type: "range", min: 0.3, max: 0.995, step: 0.005, value: p.tau });
  const w = h("input", { type: "range", min: 0, max: 1, step: 0.05, value: p.w });
  const budget = h("input", { type: "range", min: 0, max: 0.15, step: 0.005, value: 0 });
  const seg = h("div", { class: "seg", role: "group", "aria-label": "Règle" },
    Object.entries(RULE_FR).map(([k, v]) => h("button", { class: k === p.rule ? "on" : "", "data-rule": k, onclick: () => { p.rule = k; update(); } }, v)));
  const tiles = h("div", { class: "grid grid-3" });
  const bar = h("div", { class: "routebar" });
  const chart = h("div", { class: "chart" });
  const fusionControls = h("div", {},
    h("div", { class: "control" }, h("label", {}, "Bonus du LLM (fusion)", outW), w,
      h("p", { class: "muted", style: "font:var(--text-small)" }, "0 = le modèle rapide garde toujours sa réponse ; 1 = le LLM l'emporte presque toujours.")),
    h("div", { class: "control" }, h("label", {}, "Budget conseiller (fusion)", outB), budget,
      h("p", { class: "muted", style: "font:var(--text-small)" }, "Part des messages, parmi les moins sûrs, envoyés à un conseiller.")));

  root.append(h("div", { class: "page-head" }, h("h1", {}, "Laboratoire"),
    h("p", {}, "Faites varier le seuil et la règle de confiance : la cascade est rejouée instantanément sur 770 messages du jeu de test pour lesquels la réponse du LLM est connue.")),
  h("div", { class: "lab" },
    h("div", { class: "card" },
      h("div", { class: "control" }, h("label", {}, "Seuil τ", out), tau,
        h("p", { class: "muted", style: "font:var(--text-small)" }, `Valeur choisie sur la Calibration : ${pct(M.tau)}.`)),
      h("div", { class: "control" }, h("label", {}, "Règle de confiance"), seg),
      fusionControls,
      h("button", { class: "btn", onclick: () => { tau.value = M.tau; w.value = M.fusion_weight; budget.value = 0; p.rule = "fusion"; update(); } }, "Revenir aux valeurs de l'étude"),
      h("div", { class: "callout", style: "margin-top:var(--space-5)" }, h("b", { class: "label" }, "Pour explorer, pas pour choisir"),
        "Ces réglages sont rejoués sur le test à titre d'illustration. Dans l'étude, τ, la règle et ses paramètres ont été fixés sur la Calibration uniquement.")),
    h("div", {}, tiles, h("div", { class: "card", style: "margin-top:var(--space-6)" }, h("h3", {}, "Qui décide ?"), bar,
      h("div", { class: "legend-inline" }, ...[["--route-s1", "Modèle rapide"], ["--route-llm", "LLM"], ["--route-human", "Conseiller"]].map(([v, l]) => h("span", {}, h("i", { style: `background:${css(v)}` }), l)))),
    h("div", { class: "card", style: "margin-top:var(--space-6)" }, chart))));

  [tau, w, budget].forEach((el) => el.addEventListener("input", update));
  const base = simulate(lab, { tau: 0, rule: "self_confidence", w: 0, budget: 0 }); // S1 alone (nothing escalated)

  function update() {
    p.tau = +tau.value; p.w = +w.value; p.budget = +budget.value;
    out.textContent = pct(p.tau); outW.textContent = p.w.toFixed(2).replace(".", ","); outB.textContent = pct(p.budget);
    seg.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.rule === p.rule));
    fusionControls.style.opacity = p.rule === "fusion" ? 1 : 0.4;
    w.disabled = budget.disabled = p.rule !== "fusion";
    const r = simulate(lab, p);
    tiles.replaceChildren(
      metricTile("Précision (transmis = erreur)", pct(r.accAll), `modèle rapide seul : ${pct(base.accAll)}`, r.accAll > base.accAll),
      metricTile("Précision sur décidés", pct(r.accDecided), `${pct(1 - r.human)} des messages décidés`, r.accDecided > base.accAll),
      metricTile("Latence moyenne estimée", ms(r.latency), `coût ≈ ${usd(r.escalation * costPerLLM * 1000)} / 1 000 msgs`));
    bar.replaceChildren(
      h("div", { style: `flex-basis:${r.s1 * 100}%;background:${css("--route-s1")}` }, pct(r.s1, 0)),
      h("div", { style: `flex-basis:${r.llm * 100}%;background:${css("--route-llm")}` }, r.llm > 0.05 ? pct(r.llm, 0) : ""),
      h("div", { style: `flex-basis:${r.human * 100}%;background:${css("--route-human")}` }, r.human > 0.04 ? pct(r.human, 0) : ""));
    const grid = []; for (let t = 0.3; t <= 0.996; t += 0.01) grid.push(t);
    const curve = grid.map((t) => { const q = simulate(lab, { ...p, tau: t }); return [q.escalation, q.accAll]; }).sort((a, b) => a[0] - b[0]);
    const ys = curve.map((c) => c[1]).concat([base.accAll, r.accAll]);
    const lo = Math.floor(Math.min(...ys) * 50) / 50, hi = Math.min(1, Math.ceil(Math.max(...ys) * 50) / 50 + 0.01);
    chart.replaceChildren(lineChart({
      series: [
        { points: [[0, base.accAll], [Math.max(...curve.map((c) => c[0])), base.accAll]], color: css("--slate-500"), dash: "5 5", name: "modèle rapide seul" },
        { points: curve, color: css("--accent"), width: 2.5, name: RULE_FR[p.rule] },
      ],
      marks: [{ x: r.escalation, y: r.accAll, color: css("--accent-strong"), label: `${pct(r.escalation, 0)} escaladés` }],
      xr: [0, Math.max(0.6, Math.ceil(Math.max(...curve.map((c) => c[0])) * 10) / 10)], yr: [lo, hi],
      xlabel: "Part des messages escaladés au LLM (selon τ)", ylabel: `Précision (dès ${pct(lo, 0)})`,
      title: "Précision de la cascade selon la part escaladée",
    }));
  }
  update();
}
