// "Parcours d'un message": an animated walk of one message through the cascade.
import { h, s, pct, ms, css, routeBadge } from "./util.js";

// The journey is started on purpose (button click), so it animates even when the OS asks for reduced
// motion (Windows "show animations" off); the speed selector gives control instead.
const sleep = (t) => new Promise((r) => setTimeout(r, t));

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
    s("circle", { cx: x, cy: y, r: 44, class: "ring", stroke: color }),
    s("circle", { cx: x, cy: y, r: 34, fill: color }),
    s("text", { x, y: y + 7, "text-anchor": "middle", style: "font:700 20px var(--font-sans);fill:#fff" }, glyph),
    s("text", { x, y: y - 50, "text-anchor": "middle", class: "node-label" }, label),
    s("text", { x, y: y + 60, "text-anchor": "middle", class: "node-sub" }, sub));
  const diamond = (id, x, y, label) => s("g", { id, class: "node" },
    s("circle", { cx: x, cy: y, r: 36, class: "ring", stroke: css("--text-primary") }),
    s("rect", { x: x - 20, y: y - 20, width: 40, height: 40, rx: 6, transform: `rotate(45 ${x} ${y})`, fill: "#fff", stroke: css("--text-primary"), "stroke-width": 2 }),
    s("text", { x, y: y + 5, "text-anchor": "middle", style: "font:700 14px var(--font-sans);fill:var(--text-primary)" }, "?"),
    s("text", { x, y: y + 52, "text-anchor": "middle", class: "node-sub" }, label));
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

async function travel(svg, edgeId, color, dur = 1200) {
  const path = svg.querySelector(`#${edgeId}`), dot = svg.querySelector("#dot");
  path.classList.add("lit");
  path.style.stroke = color;
  const L = path.getTotalLength();
  await new Promise((resolve) => {
    const t0 = performance.now();
    const step = (t) => {
      const k = dur <= 0 ? 1 : Math.max(0, Math.min(1, (t - t0) / dur));
      const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
      const p = path.getPointAtLength(L * e);
      dot.setAttribute("cx", p.x); dot.setAttribute("cy", p.y);
      k < 1 ? requestAnimationFrame(step) : resolve();
    };
    requestAnimationFrame(step);
  });
}
const pulse = (svg, id) => { const n = svg.querySelector(`#${id}`); n.classList.remove("pulse", "working"); void n.getBBox(); n.classList.add("pulse"); };
const working = (svg, id, on = true) => svg.querySelector(`#${id}`).classList.toggle("working", on);
const STEPS = ["Lecture par S1", "Seuil τ", "LLM", "Règle de confiance", "Décision"];
const SPEEDS = { slow: { fr: "Lente", k: 1.6 }, normal: { fr: "Normale", k: 1 }, fast: { fr: "Rapide", k: 0.45 } };


// ---- page ----
export function renderJourney(root, state) {
  const { meta } = state;
  if (!meta) { root.append(h("p", {}, "Données introuvables : lancez `python -m cascade.cli export-web-data`.")); return; }
  let rule = "fusion";
  let speed = "normal";
  let current = null; // last finished trace (a rule switch re-evaluates it instantly)
  let selected = null; // pre-computed example picked from the chips
  let playing = false;

  const text = h("textarea", { placeholder: "Ex. : ma carte n'est toujours pas arrivée — en anglais : My card still hasn't arrived", readonly: !state.live });
  const useLLM = h("input", { type: "checkbox", checked: true, disabled: !state.live });
  const go = h("button", { class: "btn primary", disabled: true }, "Classer");
  const status = h("p", { class: "muted", style: "font:var(--text-small);margin-top:var(--space-2)" },
    state.live ? `Mode direct : S1 + ${meta.s2_model} (réponses LLM mises en cache).`
      : "Démo hors ligne : choisissez un exemple pré-calculé du jeu de test. Pour vos propres messages : python -m cascade.cli serve.");
  const segOf = (opts, cur, label, onPick) => {
    const el = h("div", { class: "seg", role: "group", "aria-label": label },
      Object.entries(opts).map(([k, v]) => h("button", { class: k === cur ? "on" : "", "data-k": k,
        onclick: () => { el.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.k === k)); onPick(k); } }, v.fr)));
    return el;
  };
  const ruleHelp = h("p", { class: "muted", style: "font:var(--text-small);margin-top:var(--space-2)" }, RULES[rule].help);
  const seg = segOf(RULES, rule, "Règle de confiance", (k) => {
    rule = k; ruleHelp.textContent = RULES[k].help;
    if (current && !playing) play(Promise.resolve(current), true);
  });
  const speedSeg = segOf(SPEEDS, speed, "Vitesse de l'animation", (k) => { speed = k; });

  const refreshGo = () => { go.disabled = playing || !text.value.trim() || (!state.live && !selected); };
  const chipEls = [];
  const picks = ["s1", "rescue", "llm_wrong", "human"].map((k) => state.examples.find((e) => e.kind === k)).filter(Boolean);
  const more = state.examples.filter((e) => !picks.includes(e));
  const chip = (ex) => {
    const el = h("button", { class: "chip", onclick: () => {
      if (playing) return;
      selected = ex; text.value = ex.text; current = null;
      chipEls.forEach((c) => c.classList.toggle("selected", c === el));
      resetStage();
      caption.innerHTML = "Message prêt. Cliquez sur <b>Classer</b> pour suivre son parcours.";
      refreshGo();
    } }, h("span", { class: "tag" }, KIND_FR[ex.kind]), ex.text.length > 60 ? ex.text.slice(0, 58) + "…" : ex.text);
    chipEls.push(el);
    return el;
  };
  text.addEventListener("input", () => {
    if (selected && text.value !== selected.text) { selected = null; chipEls.forEach((c) => c.classList.remove("selected")); }
    refreshGo();
  });

  const svg = pipelineSVG();
  const steps = h("div", { class: "steps" }, STEPS.map((t) => h("span", {}, t)));
  const caption = h("div", { class: "stage-caption", "aria-live": "polite" }, "Choisissez un exemple ou écrivez un message, puis cliquez sur Classer.");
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
        h("h3", { style: "margin-top:var(--space-5)" }, "Règle de confiance"), seg, ruleHelp,
        h("h3", { style: "margin-top:var(--space-5)" }, "Vitesse de l'animation"), speedSeg),
      h("div", {}, h("div", { class: "card stage" }, svg, steps, caption), card)));

  go.addEventListener("click", () => {
    const msg = text.value.trim();
    if (!msg || playing) return;
    const isExample = selected && msg === selected.text.trim();
    let source;
    if (state.live) {
      source = fetch("/api/classify", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: msg, use_llm: useLLM.checked }) })
        .then(async (r) => {
          const tr = await r.json();
          if (!r.ok) throw new Error(tr.error || r.status);
          if (isExample) tr.gold = selected.gold;
          return tr;
        });
    } else if (isExample) {
      source = Promise.resolve(normalise({ ...selected.trace, text: selected.text, gold: selected.gold }, meta));
    } else {
      caption.textContent = "Démo hors ligne : choisissez un des exemples.";
      return;
    }
    play(source);
  });

  let runId = 0;
  function resetStage() {
    runId++;
    svg.querySelectorAll(".edge").forEach((e) => { e.classList.remove("lit"); e.style.stroke = ""; });
    svg.querySelectorAll(".node").forEach((n) => n.classList.remove("dim", "pulse", "working"));
    const dot = svg.querySelector("#dot"); dot.setAttribute("cx", 63); dot.setAttribute("cy", 200); dot.setAttribute("opacity", 0);
    steps.querySelectorAll("span").forEach((sp) => sp.classList.remove("active", "done", "skip"));
    card.classList.remove("show"); card.replaceChildren();
    document.querySelectorAll(".mini-pipeline .dot").forEach((d) => d.classList.remove("on"));
  }

  async function play(source, instant = false) {
    resetStage();
    const my = runId;
    const alive = () => my === runId;
    playing = !instant; refreshGo();
    if (!instant) go.textContent = "Classement…";
    try { await run(source, instant, alive); }
    finally { if (alive()) { playing = false; go.textContent = "Classer"; refreshGo(); } }
  }

  async function run(source, instant, alive) {
    const k = SPEEDS[speed].k;
    const blue = css("--route-s1"), amber = css("--route-llm"), red = css("--route-human");
    const wait = (t) => (instant ? Promise.resolve() : sleep(t * k));
    const move = (id, c, d = 1200) => travel(svg, id, c, instant ? 0 : d * k);
    const step = (i) => {
      steps.querySelectorAll(".active").forEach((x) => { x.classList.remove("active"); x.classList.add("done"); });
      steps.children[i].classList.add("active");
    };
    const nextFrame = (fn) => requestAnimationFrame(() => requestAnimationFrame(fn));
    const reveal = (el) => { el.classList.add("reveal"); nextFrame(() => el.classList.add("in")); return el; };
    svg.querySelector("#dot").setAttribute("opacity", 1);

    // 1. the message travels to S1, which reads it (a live request runs meanwhile)
    step(0);
    caption.innerHTML = "Le message part vers le modèle rapide…";
    await move("e0", blue, 1300); if (!alive()) return;
    working(svg, "n-s1");
    document.querySelector(".mini-pipeline .dot.s1")?.classList.add("on");
    caption.innerHTML = '<span class="thinking">Le modèle rapide (DistilBERT) analyse le message</span>';
    let tr;
    try { [tr] = await Promise.all([source, wait(1500)]); }
    catch (e) { working(svg, "n-s1", false); caption.innerHTML = `<b>Erreur :</b> ${e.message}`; return; }
    if (!alive()) return;
    pulse(svg, "n-s1");

    const rules = applyRules(tr, meta.fusion_weight);
    const final = !tr.escalated ? { route: "s1", label: tr.s1.label }
      : tr.llm && rules ? (rules[rule].label ? { route: "llm", label: rules[rule].label } : { route: "human", label: null })
      : { route: "human", label: null };

    const head = h("div", { class: "head" });
    const meter = h("div", { class: "meter" });
    const cands = h("div", { class: "cands" });
    const llmPanel = h("div", { class: "llm-panel" });
    card.append(head, meter, h("div", { class: "grid grid-2" }, h("div", {}, h("p", { class: "caption" }, "Propositions du modèle rapide"), cands), llmPanel));
    card.classList.add("show");
    caption.innerHTML = "Le modèle rapide classe ses 5 intentions les plus probables…";
    for (const [i, l] of tr.s1.topk.entries()) {
      const row = h("div", { class: `cand${i === 0 ? " top" : ""}`, "data-label": l },
        h("span", { class: "mono" }, l), h("div", { class: "bar" }, h("i")), h("span", { class: "v" }, pct(tr.s1.probs[i])));
      cands.append(row);
      nextFrame(() => { row.classList.add("in"); row.querySelector("i").style.width = `${Math.max(1, tr.s1.probs[i] * 100)}%`; });
      await wait(300); if (!alive()) return;
    }
    caption.innerHTML = `Proposition principale : <b class="mono">${tr.s1.label}</b> (${readable(tr.s1.label)}).`;
    await wait(1500); if (!alive()) return;

    // 2. the threshold gate
    step(1);
    caption.innerHTML = "Est-il assez sûr de lui ? Sa confiance calibrée est comparée au seuil τ…";
    await move("e1", blue, 1000); if (!alive()) return;
    working(svg, "n-g1");
    const accept = !tr.escalated;
    meter.append(h("div", { class: "track" }, h("div", { class: "fill", style: `background:${accept ? blue : amber}` }),
      h("div", { class: "tick", style: `left:${tr.tau * 100}%` }, h("span", {}, `τ = ${pct(tr.tau)}`))),
      h("div", { class: "legend" }, h("span", {}, "Confiance calibrée du modèle rapide"), h("b", {}, pct(tr.s1.conf))));
    reveal(meter);
    nextFrame(() => (meter.querySelector(".fill").style.width = `${tr.s1.conf * 100}%`));
    await wait(1500); if (!alive()) return;
    pulse(svg, "n-g1");
    caption.innerHTML = accept
      ? `Confiance <b>${pct(tr.s1.conf)}</b> ≥ τ = ${pct(tr.tau)} : le modèle rapide décide seul.`
      : `Confiance <b>${pct(tr.s1.conf)}</b> &lt; τ = ${pct(tr.tau)} : trop incertain, le message est transmis au LLM avec les 5 propositions.`;
    await wait(1800); if (!alive()) return;

    if (accept) {
      ["n-llm", "n-g2", "n-hum"].forEach((id) => svg.querySelector(`#${id}`).classList.add("dim"));
      steps.children[2].classList.add("skip"); steps.children[3].classList.add("skip");
      step(4);
      await move("e2", blue, 1700); if (!alive()) return;
      pulse(svg, "n-ok");
      llmPanel.append(reveal(h("div", {}, h("p", { class: "caption" }, "LLM"), h("p", { class: "muted" }, "Non sollicité : coût nul, réponse en ~75 ms."))));
      finish(final, tr, head);
      return;
    }

    // 3. the LLM picks among the candidates
    step(2);
    caption.innerHTML = "Le message et les 5 propositions partent vers le LLM…";
    await move("e3", amber, 1300); if (!alive()) return;
    working(svg, "n-llm");
    document.querySelector(".mini-pipeline .dot.llm")?.classList.add("on");
    llmPanel.append(reveal(h("p", { class: "caption" }, "LLM — choix parmi les propositions (ordre mélangé)")));
    if (!tr.llm || tr.llm.error) {
      working(svg, "n-llm", false);
      llmPanel.append(h("p", { class: "muted" }, tr.llm && tr.llm.error ? `LLM indisponible : ${tr.llm.error}` : "LLM désactivé."));
      caption.innerHTML = "Pas de réponse du LLM : le message va à un conseiller.";
      step(4);
      await move("e6", red, 1400); if (!alive()) return;
      pulse(svg, "n-hum");
      finish({ route: "human", label: null }, tr, head);
      return;
    }
    const chips = h("div", { class: "chips" }, (tr.llm.candidates || tr.s1.topk).map((c) =>
      h("span", { class: "badge sm", style: "background:var(--bg-subtle);color:var(--text-secondary)", "data-c": c }, c)));
    llmPanel.append(reveal(chips));
    caption.innerHTML = '<span class="thinking">Le LLM lit le message et pèse chaque intention candidate</span>';
    for (const c of chips.querySelectorAll("[data-c]")) {
      c.classList.add("scan"); await wait(450); c.classList.remove("scan");
      if (!alive()) return;
    }
    await wait(500); if (!alive()) return;
    pulse(svg, "n-llm");
    const choice = tr.llm.label;
    chips.querySelectorAll("[data-c]").forEach((c) => {
      if (c.dataset.c === choice) c.className = "badge sm llm"; else c.style.opacity = ".4";
    });
    const row = cands.querySelector(`[data-label="${choice}"]`);
    if (row) { row.classList.add("llm-choice"); row.querySelector(".mono").append(h("span", { class: "note" }, "  · choix du LLM")); }
    append(llmPanel,
      reveal(h("p", {}, choice ? h("b", { class: "mono" }, choice) : h("b", {}, "aucune des propositions"))),
      tr.llm.rationale ? reveal(h("p", { class: "rationale" }, `« ${tr.llm.rationale} »`)) : null,
      tr.llm.latency_ms ? reveal(h("p", { class: "muted", style: "font:var(--text-small)" }, `${ms(tr.llm.latency_ms)}${tr.llm.cached ? " · réponse en cache" : ""}`)) : null);
    caption.innerHTML = choice
      ? `Le LLM choisit <b class="mono">${choice}</b>${choice === tr.s1.label ? " — comme le modèle rapide." : " — différent du modèle rapide."}`
      : "Le LLM ne retient aucune proposition.";
    await wait(2000); if (!alive()) return;

    // 4. the trust rule
    step(3);
    caption.innerHTML = "Peut-on croire le LLM ? La règle de confiance tranche…";
    await move("e4", amber, 1000); if (!alive()) return;
    working(svg, "n-g2");
    const rulesBox = h("div", { class: "rules" });
    llmPanel.append(rulesBox);
    for (const [key, v] of Object.entries(RULES)) {
      rulesBox.append(reveal(h("div", { class: `rule${key === rule ? " active" : ""}` }, h("b", {}, v.fr),
        rules[key].label ? h("span", { class: "mono" }, rules[key].label) : h("span", {}, "→ conseiller"))));
      await wait(450); if (!alive()) return;
    }
    await wait(700); if (!alive()) return;
    pulse(svg, "n-g2");
    const keptS1 = rule === "fusion" && final.label && final.label === tr.s1.label && tr.llm.label && tr.llm.label !== tr.s1.label;
    caption.innerHTML = `Règle « ${RULES[rule].fr} » : ${final.route !== "llm" ? "réponse rejetée, transmis à un conseiller."
      : keptS1 ? `le modèle rapide, nettement plus sûr de sa réponse, la garde (<b class="mono">${final.label}</b>).`
      : `réponse du LLM acceptée (<b class="mono">${final.label}</b>).`}`;
    await wait(1800); if (!alive()) return;

    // 5. the decision
    step(4);
    if (final.route === "llm") {
      svg.querySelector("#n-hum").classList.add("dim");
      await move("e5", amber, 1400); if (!alive()) return;
      pulse(svg, "n-ok");
    } else {
      svg.querySelector("#n-ok").classList.add("dim");
      await move("e6", red, 1400); if (!alive()) return;
      pulse(svg, "n-hum");
      document.querySelector(".mini-pipeline .dot.human")?.classList.add("on");
    }
    finish(final, tr, head);
  }

  function finish(final, tr, head) {
    current = tr;
    steps.querySelectorAll(".active").forEach((x) => { x.classList.remove("active"); x.classList.add("done"); });
    const intent = final.label
      ? h("div", {}, h("div", { class: "intent" }, readable(final.label)), h("div", { class: "raw" }, final.label))
      : h("div", {}, h("div", { class: "intent" }, "Transmis à un conseiller"), h("div", { class: "raw" }, "le LLM n'était pas assez sûr"));
    const goldNote = tr.gold ? h("p", { class: "muted", style: "font:var(--text-small)" },
      "Intention réelle (jeu de test) : ", h("span", { class: "mono" }, tr.gold), final.label ? (final.label === tr.gold ? " ✓" : " ✗") : "") : null;
    const box = h("div", { class: "reveal" }, intent, goldNote);
    head.append(box, routeBadge(final.route));
    requestAnimationFrame(() => requestAnimationFrame(() => box.classList.add("in")));
  }
}
