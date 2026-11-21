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
  const svg = s("svg", { viewBox: "0 56 1000 288", role: "img", "aria-label": "Schéma de la cascade" });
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
const SPEEDS = { slow: { fr: "Lente", k: 1.6 }, normal: { fr: "Normale", k: 1 }, fast: { fr: "Rapide", k: 0.45 } };


// ---- page ----
// Layout is fixed from the start: the diagram, a caption line and four step panels (S1, threshold, LLM,
// decision) of constant size. Playing a message only fills the panels, so nothing grows or rescales.
const PANELS = [
  { title: "Modèle rapide (S1)", color: "--route-s1", lines: 5 },
  { title: "Seuil de confiance τ", color: "--text-primary", lines: 3 },
  { title: "LLM (S2)", color: "--route-llm", lines: 4 },
  { title: "Règle et décision", color: "--accent", lines: 4 },
];
const STATE_FR = { wait: "En attente", active: "En cours…", done: "Terminé", skip: "Non sollicité" };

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
      : h("span", { title: "Pour classer vos propres messages : python -m cascade.cli serve" }, "Démo hors ligne : exemples pré-calculés."));
  const segOf = (opts, cur, label, onPick) => {
    const el = h("div", { class: "seg", role: "group", "aria-label": label },
      Object.entries(opts).map(([k, v]) => h("button", { class: k === cur ? "on" : "", "data-k": k, title: v.help || null,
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
      say("", "Message prêt. Cliquez sur <b>Classer</b> pour suivre son parcours.");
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
  const capNum = h("span", { class: "n" });
  const capText = h("span", {});
  const caption = h("div", { class: "stage-caption", "aria-live": "polite" }, capNum, capText);
  const say = (n, html) => { capNum.textContent = n; capText.innerHTML = html; };
  say("", "Choisissez un exemple ou écrivez un message, puis cliquez sur <b>Classer</b>.");

  const panels = PANELS.map((p, i) => {
    const st = h("span", { class: "st" });
    const body = h("div", { class: "body" });
    const el = h("section", { class: "jpanel", style: `--pc:var(${p.color})` },
      h("header", {}, h("span", { class: "num" }, String(i + 1)), h("b", {}, p.title), st), body);
    return { el, st, body, lines: p.lines };
  });
  const setPanel = (i, stt) => { const p = panels[i]; p.el.dataset.state = stt; p.st.textContent = STATE_FR[stt]; };
  const placeholder = (p) => h("div", { class: "placeholder" },
    Array.from({ length: p.lines }, (_, j) => h("i", { style: `width:${[92, 74, 84, 60, 70][j % 5]}%` })));

  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Parcours d'un message"),
      h("p", {}, "Le modèle rapide répond quand sa confiance calibrée dépasse le seuil τ. Sinon, le LLM choisit parmi ses cinq propositions, et une règle de confiance décide si sa réponse est acceptée ou transmise à un conseiller.")),
    h("div", { class: "journey" },
      h("div", { class: "card controls" }, h("div", { class: "inner" },
        h("h3", {}, "Message client"), text,
        h("div", { class: "row", style: "margin-top:var(--space-3)" }, go, h("label", { class: "switch" }, useLLM, "Utiliser le LLM")),
        status,
        h("h3", { style: "margin-top:var(--space-4)" }, "Exemples (jeu de test)"),
        h("div", { class: "chips examples" }, picks.map(chip), more.map(chip)))),
      h("div", { class: "card stage" }, svg, caption,
        h("div", { class: "toolbar" },
          h("div", {}, h("span", { class: "caption" }, "Règle de confiance"), h("div", { class: "row" }, seg, ruleHelp)),
          h("div", {}, h("span", { class: "caption" }, "Vitesse"), speedSeg))),
      h("div", { class: "jpanels" }, panels.map((p) => p.el))));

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
      say("", "Démo hors ligne : choisissez un des exemples.");
      return;
    }
    const box = document.querySelector(".jpanels").getBoundingClientRect();
    if (box.bottom > innerHeight) svg.closest(".stage").scrollIntoView({ behavior: "smooth", block: "start" });
    play(source);
  });

  let runId = 0;
  function resetStage() {
    runId++;
    svg.querySelectorAll(".edge").forEach((e) => { e.classList.remove("lit"); e.style.stroke = ""; });
    svg.querySelectorAll(".node").forEach((n) => n.classList.remove("dim", "pulse", "working"));
    const dot = svg.querySelector("#dot"); dot.setAttribute("cx", 63); dot.setAttribute("cy", 200); dot.setAttribute("opacity", 0);
    panels.forEach((p, i) => { setPanel(i, "wait"); p.body.replaceChildren(placeholder(p)); });
    document.querySelectorAll(".mini-pipeline .dot").forEach((d) => d.classList.remove("on"));
  }
  resetStage();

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
    const nextFrame = (fn) => requestAnimationFrame(() => requestAnimationFrame(fn));
    const reveal = (el) => { el.classList.add("reveal"); nextFrame(() => el.classList.add("in")); return el; };
    const fill = (i, ...kids) => panels[i].body.replaceChildren(...kids.filter((x) => x != null));
    const add = (i, ...kids) => append(panels[i].body, ...kids);
    svg.querySelector("#dot").setAttribute("opacity", 1);

    // 1. the message travels to S1, which reads it (a live request runs meanwhile)
    setPanel(0, "active");
    say("1", "Le message part vers le modèle rapide…");
    await move("e0", blue, 1300); if (!alive()) return;
    working(svg, "n-s1");
    document.querySelector(".mini-pipeline .dot.s1")?.classList.add("on");
    say("1", '<span class="thinking">Le modèle rapide (DistilBERT) analyse le message</span>');
    let tr;
    try { [tr] = await Promise.all([source, wait(1500)]); }
    catch (e) { working(svg, "n-s1", false); say("!", `<b>Erreur :</b> ${e.message}`); return; }
    if (!alive()) return;
    pulse(svg, "n-s1");

    const rules = applyRules(tr, meta.fusion_weight);
    const final = !tr.escalated ? { route: "s1", label: tr.s1.label }
      : tr.llm && rules ? (rules[rule].label ? { route: "llm", label: rules[rule].label } : { route: "human", label: null })
      : { route: "human", label: null };

    say("1", "Le modèle rapide classe ses 5 intentions les plus probables…");
    fill(0);
    for (const [i, l] of tr.s1.topk.entries()) {
      const row = h("div", { class: `cand${i === 0 ? " top" : ""}`, "data-label": l },
        h("span", { class: "mono", title: l }, l), h("div", { class: "bar" }, h("i")), h("span", { class: "v" }, pct(tr.s1.probs[i])));
      add(0, reveal(row));
      nextFrame(() => (row.querySelector("i").style.width = `${Math.max(1, tr.s1.probs[i] * 100)}%`));
      await wait(300); if (!alive()) return;
    }
    say("1", `Proposition principale : <b class="mono">${tr.s1.label}</b> (${readable(tr.s1.label)}).`);
    await wait(1500); if (!alive()) return;
    setPanel(0, "done");

    // 2. the threshold gate
    setPanel(1, "active");
    say("2", "Est-il assez sûr de lui ? Sa confiance calibrée est comparée au seuil τ…");
    await move("e1", blue, 1000); if (!alive()) return;
    working(svg, "n-g1");
    const accept = !tr.escalated;
    const gauge = h("div", { class: "gauge" },
      h("div", { class: "track" }, h("div", { class: "fill", style: `background:${accept ? blue : amber}` }), h("div", { class: "tick", style: `left:${tr.tau * 100}%` })),
      h("div", { class: "nums" }, h("div", {}, "Confiance calibrée", h("b", {}, pct(tr.s1.conf))), h("div", { style: "text-align:right" }, "Seuil τ", h("b", {}, pct(tr.tau)))));
    fill(1, reveal(gauge));
    nextFrame(() => (gauge.querySelector(".fill").style.width = `${tr.s1.conf * 100}%`));
    await wait(1500); if (!alive()) return;
    pulse(svg, "n-g1");
    add(1, reveal(h("div", { class: `verdict ${accept ? "s1" : "llm"}` }, accept
      ? "Confiance ≥ τ : le modèle rapide décide seul."
      : "Confiance < τ : trop incertain, le message part au LLM avec les 5 propositions.")));
    say("2", accept
      ? `Confiance <b>${pct(tr.s1.conf)}</b> ≥ τ = ${pct(tr.tau)} : le modèle rapide décide seul.`
      : `Confiance <b>${pct(tr.s1.conf)}</b> &lt; τ = ${pct(tr.tau)} : le message est transmis au LLM.`);
    await wait(1800); if (!alive()) return;
    setPanel(1, "done");

    if (accept) {
      ["n-llm", "n-g2", "n-hum"].forEach((id) => svg.querySelector(`#${id}`).classList.add("dim"));
      setPanel(2, "skip");
      fill(2, reveal(h("p", { class: "note-muted" }, "Non sollicité : coût nul, réponse en ~75 ms.")));
      setPanel(3, "active");
      say("4", "Décision immédiate du modèle rapide.");
      await move("e2", blue, 1700); if (!alive()) return;
      pulse(svg, "n-ok");
      fill(3);
      finish(final, tr);
      return;
    }

    // 3. the LLM picks among the candidates
    setPanel(2, "active");
    say("3", "Le message et les 5 propositions partent vers le LLM…");
    await move("e3", amber, 1300); if (!alive()) return;
    working(svg, "n-llm");
    document.querySelector(".mini-pipeline .dot.llm")?.classList.add("on");
    if (!tr.llm || tr.llm.error) {
      working(svg, "n-llm", false);
      fill(2, h("p", { class: "note-muted" }, tr.llm && tr.llm.error ? `LLM indisponible : ${tr.llm.error}` : "LLM désactivé."));
      setPanel(2, "done"); setPanel(3, "active");
      say("4", "Pas de réponse du LLM : le message va à un conseiller.");
      await move("e6", red, 1400); if (!alive()) return;
      pulse(svg, "n-hum");
      fill(3);
      finish({ route: "human", label: null }, tr);
      return;
    }
    const chips = h("div", { class: "cchips" }, (tr.llm.candidates || tr.s1.topk).map((c) => h("span", { "data-c": c, title: c }, c)));
    fill(2, h("p", { class: "caption", style: "margin-bottom:var(--space-2)" }, "Candidats (ordre mélangé)"), reveal(chips));
    say("3", '<span class="thinking">Le LLM lit le message et pèse chaque intention candidate</span>');
    for (const c of chips.querySelectorAll("[data-c]")) {
      c.classList.add("scan"); await wait(450); c.classList.remove("scan");
      if (!alive()) return;
    }
    await wait(500); if (!alive()) return;
    pulse(svg, "n-llm");
    const choice = tr.llm.label;
    chips.querySelectorAll("[data-c]").forEach((c) => c.classList.add(c.dataset.c === choice ? "pick" : "out"));
    const row = panels[0].body.querySelector(`[data-label="${choice}"]`);
    if (row) row.querySelector(".mono").append(h("span", { class: "tag" }, "LLM"));
    add(2,
      reveal(h("div", { class: "choice" }, choice ? readable(choice) : "Aucune des propositions")),
      tr.llm.rationale ? reveal(h("p", { class: "rationale", title: tr.llm.rationale }, `« ${tr.llm.rationale} »`)) : null,
      tr.llm.latency_ms ? reveal(h("p", { class: "note-muted", style: "margin-top:var(--space-1)" }, `${ms(tr.llm.latency_ms)}${tr.llm.cached ? " · réponse en cache" : ""}`)) : null);
    say("3", choice
      ? `Le LLM choisit <b class="mono">${choice}</b>${choice === tr.s1.label ? " — comme le modèle rapide." : " — différent du modèle rapide."}`
      : "Le LLM ne retient aucune proposition.");
    await wait(2000); if (!alive()) return;
    setPanel(2, "done");

    // 4. the trust rule, then the decision
    setPanel(3, "active");
    say("4", "Peut-on croire le LLM ? La règle de confiance tranche…");
    await move("e4", amber, 1000); if (!alive()) return;
    working(svg, "n-g2");
    const box = h("div", { class: "rules3" });
    fill(3, box);
    for (const [key, v] of Object.entries(RULES)) {
      box.append(reveal(h("div", { class: key === rule ? "on" : "" }, h("b", {}, v.fr),
        h("span", { title: rules[key].label || "" }, rules[key].label ? readable(rules[key].label) : "→ conseiller"))));
      await wait(450); if (!alive()) return;
    }
    await wait(700); if (!alive()) return;
    pulse(svg, "n-g2");
    const keptS1 = rule === "fusion" && final.label && final.label === tr.s1.label && tr.llm.label && tr.llm.label !== tr.s1.label;
    say("4", `Règle « ${RULES[rule].fr} » : ${final.route !== "llm" ? "réponse rejetée, transmis à un conseiller."
      : keptS1 ? `le modèle rapide, nettement plus sûr de sa réponse, la garde (<b class="mono">${final.label}</b>).`
      : `réponse du LLM acceptée (<b class="mono">${final.label}</b>).`}`);
    await wait(1500); if (!alive()) return;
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
    finish(final, tr);
  }

  function finish(final, tr) {
    current = tr;
    setPanel(3, "done");
    const intent = final.label
      ? h("div", {}, h("div", { class: "intent" }, readable(final.label)), h("div", { class: "raw" }, final.label))
      : h("div", {}, h("div", { class: "intent" }, "Transmis à un conseiller"), h("div", { class: "raw" }, "aucune réponse automatique fiable"));
    const res = h("div", { class: "final reveal" }, routeBadge(final.route, "sm"), intent);
    const ok = final.label ? final.label === tr.gold : null;
    const gold = tr.gold ? h("p", { class: "gold reveal", title: tr.gold },
      ok == null ? null : h("span", { class: `verdict-pill ${ok ? "ok" : "ko"}` }, ok ? "✓ juste" : "✗ faux"),
      "Réel : ", h("span", { class: "mono" }, tr.gold)) : null;
    append(panels[3].body, res, gold);
    requestAnimationFrame(() => requestAnimationFrame(() => { res.classList.add("in"); gold?.classList.add("in"); }));
    say("✓", final.route === "human"
      ? "Terminé : le message attend un conseiller humain."
      : `Terminé : <b>${readable(final.label)}</b>${final.route === "s1" ? " — décidé par le modèle rapide." : " — décidé après consultation du LLM."}`);
  }
}
