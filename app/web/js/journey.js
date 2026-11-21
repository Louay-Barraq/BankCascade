// "Parcours d'un message": an animated walk of one message through the cascade.
import { h, s, pct, ms, css, routeBadge, sleep } from "./util.js";

const RULES = {
  self_confidence: { fr: "Auto-confiance", help: "Le LLM est cru sauf s'il se dit peu sûr." },
  agreement: { fr: "Accord", help: "Le LLM n'est cru que s'il confirme le modèle rapide ; sinon, conseiller." },
  fusion: { fr: "Fusion", help: "Le choix du LLM reçoit un bonus ; le modèle rapide garde sa réponse s'il est nettement plus sûr." },
};
const KIND_FR = { s1: "S1 sûr", rescue: "LLM corrige", llm_wrong: "LLM se trompe", human: "Conseiller" };
const readable = (l) => (l ? l.replace(/_/g, " ").replace(/\?$/, "") : "—");

const append = (el, ...kids) => el.append(...kids.filter((k) => k != null));

// ---- trace normalisation (live API trace or pre-computed example) and trust rules ----
function normalise(t, meta) {
  if (t.s1 && t.s1.topk) return t; // already the live shape
  return {
    text: t.text, tau: meta.tau,
    s1: { label: t.s1_topk[0], conf: t.s1_conf, topk: t.s1_topk, probs: t.s1_probs },
    escalated: t.route !== "s1",
    llm: t.route === "s1" ? null : {
      candidates: t.llm_candidates, label: t.llm_label, rationale: t.llm_rationale,
      valid: t.defer_reason !== "invalid", none_of_these: t.defer_reason === "none_of_these",
      trusted: t.llm_trusted, confidence: t.llm_trusted === false && t.llm_label ? "low" : null,
    },
    gold: t.gold,
  };
}

function applyRules(tr, weight) {
  if (!tr.escalated || !tr.llm || tr.llm.error) return null;
  const { s1, llm } = tr;
  const selfOk = llm.trusted != null ? llm.trusted : llm.valid && !llm.none_of_these && llm.label && llm.confidence !== "low";
  const idx = llm.label ? s1.topk.indexOf(llm.label) : -1;
  let fusion = { label: s1.label, score: s1.conf };
  if (idx >= 0) {
    const pl = s1.probs[idx] + weight;
    if (llm.label === s1.label) fusion = { label: s1.label, score: s1.conf + weight };
    else if (pl > s1.conf) fusion = { label: llm.label, score: pl };
  }
  return {
    self_confidence: { label: selfOk ? llm.label : null },
    agreement: { label: llm.label && llm.label === s1.label ? llm.label : null },
    fusion,
  };
}

// ---- the pipeline drawing ----
function pipelineSVG() {
  const blue = css("--route-s1"), amber = css("--route-llm"), red = css("--route-human"), teal = css("--accent");
  const svg = s("svg", { viewBox: "0 0 1000 380", role: "img", "aria-label": "Schéma de la cascade" });
  const edge = (id, d) => s("path", { id, d, class: "edge" });
  svg.append(
    edge("e0", "M96,200 L174,200"), edge("e1", "M246,200 L344,200"),
    edge("e2", "M372,174 L372,90 L842,90"), edge("e3", "M400,200 L524,200"),
    edge("e4", "M596,200 L704,200"), edge("e5", "M732,174 L732,90 L842,90"),
    edge("e6", "M732,226 L732,310 L842,310"),
    s("text", { x: 470, y: 80, class: "edge-label", "text-anchor": "middle" }, "conf ≥ τ : décision immédiate"),
    s("text", { x: 462, y: 190, class: "edge-label", "text-anchor": "middle" }, "conf < τ"),
    s("text", { x: 790, y: 300, class: "edge-label", "text-anchor": "middle" }, "réponse rejetée"),
    s("text", { x: 790, y: 80, class: "edge-label", "text-anchor": "middle" }, "acceptée"),
  );
  const node = (id, x, y, color, label, sub, glyph) => s("g", { id, class: "node" },
    s("circle", { cx: x, cy: y, r: 34, fill: color }),
    s("text", { x, y: y + 7, "text-anchor": "middle", style: "font:700 20px var(--font-sans);fill:#fff" }, glyph),
    s("text", { x, y: y - 48, "text-anchor": "middle", class: "node-label" }, label),
    s("text", { x, y: y + 56, "text-anchor": "middle", class: "node-sub" }, sub));
  const diamond = (id, x, y, label) => s("g", { id, class: "node" },
    s("rect", { x: x - 20, y: y - 20, width: 40, height: 40, rx: 6, transform: `rotate(45 ${x} ${y})`, fill: "#fff", stroke: css("--text-primary"), "stroke-width": 2 }),
    s("text", { x, y: y + 5, "text-anchor": "middle", style: "font:700 14px var(--font-sans);fill:var(--text-primary)" }, "?"),
    s("text", { x, y: y + 48, "text-anchor": "middle", class: "node-sub" }, label));
  const term = (id, y, color, label) => s("g", { id, class: "node" },
    s("rect", { x: 842, y: y - 26, width: 140, height: 52, rx: 12, fill: color }),
    s("text", { x: 912, y: y + 5, "text-anchor": "middle", style: "font:600 15px var(--font-sans);fill:#fff" }, label));
  svg.append(
    s("g", { id: "n-msg", class: "node" },
      s("rect", { x: 30, y: 176, width: 66, height: 48, rx: 14, fill: css("--bg-subtle"), stroke: css("--border-strong") }),
      s("text", { x: 63, y: 205, "text-anchor": "middle", style: "font:600 13px var(--font-sans);fill:var(--text-secondary)" }, "Message")),
    node("n-s1", 210, 200, blue, "Modèle rapide (S1)", "DistilBERT · ~75 ms", "S1"),
    diamond("n-g1", 372, 200, "seuil τ"),
    node("n-llm", 560, 200, amber, "LLM (S2)", "Qwen 7B · quelques s", "S2"),
    diamond("n-g2", 732, 200, "règle de confiance"),
    term("n-ok", 90, teal, "Décidé"),
    term("n-hum", 310, red, "Conseiller"),
    s("circle", { id: "dot", cx: 63, cy: 200, r: 9, fill: css("--text-primary"), class: "message-dot", opacity: 0 }),
  );
  return svg;
}

async function travel(svg, edgeId, color, dur = 400) {
  const path = svg.querySelector(`#${edgeId}`), dot = svg.querySelector("#dot");
  path.classList.add("lit");
  path.style.stroke = color;
  const L = path.getTotalLength();
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  await new Promise((resolve) => {
    const t0 = performance.now();
    const step = (t) => {
      const k = reduce ? 1 : Math.min(1, (t - t0) / dur);
      const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
      const p = path.getPointAtLength(L * e);
      dot.setAttribute("cx", p.x); dot.setAttribute("cy", p.y);
      k < 1 ? requestAnimationFrame(step) : resolve();
    };
    requestAnimationFrame(step);
  });
}
const pulse = (svg, id) => { const n = svg.querySelector(`#${id}`); n.classList.remove("pulse"); void n.getBBox(); n.classList.add("pulse"); };

// ---- page ----
export function renderJourney(root, state) {
  const { meta } = state;
  if (!meta) { root.append(h("p", {}, "Données introuvables : lancez `python -m cascade.cli export-web-data`.")); return; }
  let rule = "fusion";
  let current = null;

  const text = h("textarea", { placeholder: "Ex. : ma carte n'est toujours pas arrivée — en anglais : My card still hasn't arrived", disabled: !state.live });
  const useLLM = h("input", { type: "checkbox", checked: true, disabled: !state.live });
  const go = h("button", { class: "btn primary", disabled: !state.live }, "Classer");
  const status = h("p", { class: "muted", style: "font:var(--text-small);margin-top:var(--space-2)" },
    state.live ? `Mode direct : S1 + ${meta.s2_model} (réponses LLM mises en cache).`
      : "Démo hors ligne : exemples pré-calculés du jeu de test. Pour vos propres messages : python -m cascade.cli serve.");
  const seg = h("div", { class: "seg", role: "group", "aria-label": "Règle de confiance" },
    Object.entries(RULES).map(([k, v]) => h("button", { class: k === rule ? "on" : "", "data-rule": k,
      onclick: (e) => { rule = k; seg.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.rule === k)); ruleHelp.textContent = RULES[k].help; if (current) play(current, true); } }, v.fr)));
  const ruleHelp = h("p", { class: "muted", style: "font:var(--text-small);margin-top:var(--space-2)" }, RULES[rule].help);

  const picks = ["s1", "rescue", "llm_wrong", "human"].map((k) => state.examples.find((e) => e.kind === k)).filter(Boolean);
  const more = state.examples.filter((e) => !picks.includes(e));
  const chip = (ex) => h("button", { class: "chip", onclick: () => { text.value = ex.text; play({ ...normalise({ ...ex.trace, text: ex.text, gold: ex.gold }, meta) }); } },
    h("span", { class: "tag" }, KIND_FR[ex.kind]), ex.text.length > 60 ? ex.text.slice(0, 58) + "…" : ex.text);

  const svg = pipelineSVG();
  const caption = h("div", { class: "stage-caption", "aria-live": "polite" }, "Choisissez un exemple ou écrivez un message, puis suivez son parcours.");
  const card = h("div", { class: "card decision" });

  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Parcours d'un message"),
      h("p", {}, "Le modèle rapide répond quand sa confiance calibrée dépasse le seuil τ. Sinon, le LLM choisit parmi ses cinq propositions, et une règle de confiance décide si sa réponse est acceptée ou transmise à un conseiller.")),
    h("div", { class: "journey" },
      h("div", { class: "card" },
        h("h3", {}, "Message client"), text,
        h("div", { class: "row", style: "margin-top:var(--space-3)" }, go, h("label", { class: "switch" }, useLLM, "Utiliser le LLM")),
        status,
        h("h3", { style: "margin-top:var(--space-5)" }, "Exemples (jeu de test)"),
        h("div", { class: "chips" }, picks.map(chip)),
        more.length ? h("details", {}, h("summary", { class: "muted", style: "font:var(--text-small);cursor:pointer" }, `${more.length} autres exemples`), h("div", { class: "chips" }, more.map(chip))) : null,
        h("h3", { style: "margin-top:var(--space-5)" }, "Règle de confiance"), seg, ruleHelp),
      h("div", {}, h("div", { class: "card stage" }, svg, caption), card)));

  go.addEventListener("click", async () => {
    const msg = text.value.trim();
    if (!msg) return;
    go.disabled = true; go.textContent = "Classement…";
    try {
      const r = await fetch("/api/classify", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: msg, use_llm: useLLM.checked }) });
      const tr = await r.json();
      if (!r.ok) throw new Error(tr.error || r.status);
      play(tr);
    } catch (e) {
      caption.innerHTML = `<b>Erreur :</b> ${e.message}`;
    } finally { go.disabled = false; go.textContent = "Classer"; }
  });

  let runId = 0;
  async function play(tr, instant = false) {
    current = tr;
    const my = ++runId;
    const alive = () => my === runId;
    const blue = css("--route-s1"), amber = css("--route-llm"), red = css("--route-human"), teal = css("--accent");
    const wait = (t) => (instant ? Promise.resolve() : sleep(t));
    const go2 = (id, c) => (instant ? travel(svg, id, c, 0) : travel(svg, id, c));
    // reset
    svg.querySelectorAll(".edge").forEach((e) => { e.classList.remove("lit"); e.style.stroke = ""; });
    svg.querySelectorAll(".node").forEach((n) => n.classList.remove("dim", "pulse"));
    const dot = svg.querySelector("#dot"); dot.setAttribute("cx", 63); dot.setAttribute("cy", 200); dot.setAttribute("opacity", 1);
    card.classList.remove("show"); card.replaceChildren();
    document.querySelectorAll(".mini-pipeline .dot").forEach((d) => d.classList.remove("on"));
    const rules = applyRules(tr, meta.fusion_weight);
    const final = !tr.escalated ? { route: "s1", label: tr.s1.label }
      : tr.llm && rules ? (rules[rule].label ? { route: "llm", label: rules[rule].label } : { route: "human", label: null })
      : { route: "human", label: null };

    // build the card skeleton (revealed progressively)
    const head = h("div", { class: "head" });
    const meter = h("div", { class: "meter" });
    const cands = h("div", { class: "cands" });
    const llmPanel = h("div", { class: "llm-panel" });
    card.append(head, meter, h("div", { class: "grid grid-2" }, h("div", {}, h("p", { class: "caption" }, "Propositions du modèle rapide"), cands), llmPanel));

    caption.innerHTML = "Le modèle rapide lit le message…";
    await go2("e0", blue); if (!alive()) return;
    pulse(svg, "n-s1");
    document.querySelector(".mini-pipeline .dot.s1").classList.add("on");
    card.classList.add("show");
    tr.s1.topk.forEach((l, i) => {
      const row = h("div", { class: `cand${i === 0 ? " top" : ""}`, "data-label": l },
        h("span", { class: "mono" }, l), h("div", { class: "bar" }, h("i")), h("span", { class: "v" }, pct(tr.s1.probs[i])));
      cands.append(row);
      requestAnimationFrame(() => (row.querySelector("i").style.width = `${Math.max(1, tr.s1.probs[i] * 100)}%`));
    });
    caption.innerHTML = `Proposition principale : <b class="mono">${tr.s1.label}</b> (${readable(tr.s1.label)}).`;
    await wait(700); if (!alive()) return;

    await go2("e1", blue); if (!alive()) return;
    pulse(svg, "n-g1");
    const accept = !tr.escalated;
    const fillColor = accept ? blue : amber;
    meter.append(h("div", { class: "track" }, h("div", { class: "fill", style: `background:${fillColor}` }),
      h("div", { class: "tick", style: `left:${tr.tau * 100}%` }, h("span", {}, `τ = ${pct(tr.tau)}`))),
      h("div", { class: "legend" }, h("span", {}, "Confiance calibrée du modèle rapide"), h("b", {}, pct(tr.s1.conf))));
    requestAnimationFrame(() => (meter.querySelector(".fill").style.width = `${tr.s1.conf * 100}%`));
    caption.innerHTML = accept
      ? `Confiance <b>${pct(tr.s1.conf)}</b> ≥ τ = ${pct(tr.tau)} : le modèle rapide décide seul.`
      : `Confiance <b>${pct(tr.s1.conf)}</b> &lt; τ = ${pct(tr.tau)} : le message est transmis au LLM avec les 5 propositions.`;
    await wait(900); if (!alive()) return;

    if (accept) {
      svg.querySelector("#n-llm").classList.add("dim"); svg.querySelector("#n-g2").classList.add("dim"); svg.querySelector("#n-hum").classList.add("dim");
      await go2("e2", blue); if (!alive()) return;
      pulse(svg, "n-ok");
      llmPanel.append(h("p", { class: "caption" }, "LLM"), h("p", { class: "muted" }, "Non sollicité : coût nul, réponse en ~75 ms."));
      finish(final);
      return;
    }

    await go2("e3", amber); if (!alive()) return;
    pulse(svg, "n-llm");
    document.querySelector(".mini-pipeline .dot.llm").classList.add("on");
    llmPanel.append(h("p", { class: "caption" }, "LLM — choix parmi les propositions (ordre mélangé)"));
    if (!tr.llm || tr.llm.error) {
      llmPanel.append(h("p", { class: "muted" }, tr.llm && tr.llm.error ? `LLM indisponible : ${tr.llm.error}` : "LLM désactivé."));
      await go2("e6", red); finish({ route: "human", label: null }); return;
    }
    const chips = h("div", { class: "chips" }, (tr.llm.candidates || tr.s1.topk).map((c) => h("span", { class: "badge sm", style: "background:var(--bg-subtle);color:var(--text-secondary)", "data-c": c }, c)));
    llmPanel.append(chips);
    caption.innerHTML = "Le LLM lit le message et les 5 intentions candidates…";
    await wait(800); if (!alive()) return;
    const choice = tr.llm.label;
    chips.querySelectorAll("[data-c]").forEach((c) => {
      if (c.dataset.c === choice) { c.className = "badge sm llm"; } else c.style.opacity = ".45";
    });
    const row = cands.querySelector(`[data-label="${choice}"]`);
    if (row) { row.classList.add("llm-choice"); row.querySelector(".mono").append(h("span", { class: "note" }, "  · choix du LLM")); }
    append(llmPanel,
      h("p", {}, choice ? h("b", { class: "mono" }, choice) : h("b", {}, "aucune des propositions")),
      tr.llm.rationale ? h("p", { class: "rationale" }, `« ${tr.llm.rationale} »`) : null,
      tr.llm.latency_ms ? h("p", { class: "muted", style: "font:var(--text-small)" }, `${ms(tr.llm.latency_ms)}${tr.llm.cached ? " · réponse en cache" : ""}`) : null);
    caption.innerHTML = choice ? `Le LLM choisit <b class="mono">${choice}</b>${choice === tr.s1.label ? " — comme le modèle rapide." : " — différent du modèle rapide."}` : "Le LLM ne retient aucune proposition.";
    await wait(900); if (!alive()) return;

    await go2("e4", amber); if (!alive()) return;
    pulse(svg, "n-g2");
    llmPanel.append(h("div", { class: "rules" }, Object.entries(RULES).map(([k, v]) =>
      h("div", { class: `rule${k === rule ? " active" : ""}` }, h("b", {}, v.fr), rules[k].label ? h("span", { class: "mono" }, rules[k].label) : h("span", {}, "→ conseiller")))));
    const keptS1 = rule === "fusion" && final.label && final.label === tr.s1.label && tr.llm.label && tr.llm.label !== tr.s1.label;
    caption.innerHTML = `Règle « ${RULES[rule].fr} » : ${final.route !== "llm" ? "réponse rejetée, transmis à un conseiller."
      : keptS1 ? `le modèle rapide, nettement plus sûr de sa réponse, la garde (<b class="mono">${final.label}</b>).`
      : `réponse du LLM acceptée (<b class="mono">${final.label}</b>).`}`;
    await wait(700); if (!alive()) return;
    if (final.route === "llm") { svg.querySelector("#n-hum").classList.add("dim"); await go2("e5", amber); pulse(svg, "n-ok"); }
    else { svg.querySelector("#n-ok").classList.add("dim"); await go2("e6", red); pulse(svg, "n-hum"); document.querySelector(".mini-pipeline .dot.human").classList.add("on"); }
    if (!alive()) return;
    finish(final);
  }

  function finish(final) {
    const head = card.querySelector(".head");
    const intent = final.label
      ? h("div", {}, h("div", { class: "intent" }, readable(final.label)), h("div", { class: "raw" }, final.label))
      : h("div", {}, h("div", { class: "intent" }, "Transmis à un conseiller"), h("div", { class: "raw" }, "le LLM n'était pas assez sûr"));
    const goldNote = current && current.gold ? h("p", { class: "muted", style: "font:var(--text-small)" },
      `Intention réelle (jeu de test) : `, h("span", { class: "mono" }, current.gold), final.label ? (final.label === current.gold ? " ✓" : " ✗") : "") : null;
    head.append(h("div", {}, intent, goldNote), routeBadge(final.route));
  }
}
