// BankCascade — soutenance (FR, 10 min, 2 intervenants). Generated deck; edit this file, not the .pptx.
// Build:  cd presentation && node build_deck.js && ../.venv/bin/python postprocess.py BankCascade.pptx
// Design rules: ../design/DESIGN_BOOK.md (tokens from ../design/tokens.json).
//
// Morph: objects whose name starts with "!!" are matched across consecutive slides by PowerPoint.
// Elements flagged enter:"right" also get an off-slide copy on the previous slide, so they slide in;
// exit:"left" adds an off-slide copy on the next slide, so they slide out (DESIGN_BOOK §6.1).

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const W = 13.333, H = 7.5, M = 0.6;

// ---- tokens (design/tokens.json) ----
const tok = JSON.parse(fs.readFileSync(path.join(ROOT, "design/tokens.json"), "utf8"));
const B = tok.color.base;
const hex = (h) => h.replace("#", "").toUpperCase();
const C = {
  canvas: hex(B.offwhite), surface: "FFFFFF", subtle: hex(B["slate-100"]), border: hex(B["slate-200"]),
  borderStrong: hex(B["slate-300"]), text: hex(B["navy-900"]), text2: hex(B["slate-600"]), muted: hex(B["slate-500"]),
  teal: hex(B["teal-500"]), tealStrong: hex(B["teal-700"]), tealDeep: hex(B["teal-800"]), tealTint: hex(B["teal-50"]), tealLight: "7CCFC2",
  s1: hex(B["blue-600"]), s1Text: hex(B["blue-700"]), s1Tint: hex(B["blue-50"]),
  llm: hex(B["amber-600"]), llmText: hex(B["amber-700"]), llmTint: hex(B["amber-50"]),
  hum: hex(B["red-600"]), humText: hex(B["red-700"]), humTint: hex(B["red-50"]),
  navy: hex(B["navy-900"]), slateOnDark: "94A3B8",
};
const FONT = "Inter", MONO = "Consolas";
const NB = " "; // narrow no-break space (French: before % ; : ! ? and as thousands separator)

// ---- results (filled automatically when the runs exist) ----
function latestMetrics(kind) {
  const dir = path.join(ROOT, "results");
  if (!fs.existsSync(dir)) return null;
  const runs = fs.readdirSync(dir).filter((d) => d.includes(kind)).sort();
  for (let i = runs.length - 1; i >= 0; i--) {
    const f = path.join(dir, runs[i], "metrics.json");
    if (fs.existsSync(f)) return JSON.parse(fs.readFileSync(f, "utf8"));
  }
  return null;
}
function runMetrics(runId) {
  const f = path.join(ROOT, "results", runId, "metrics.json");
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : null;
}
// Slide 10 is pinned to the reference go/no-go probe (D-011): later probe runs (latency check,
// prompt v2, escalated-set variants) must not silently replace it. Override with BANKCASCADE_PROBE_RUN.
const PROBE_RUN = process.env.BANKCASCADE_PROBE_RUN || "20261120-005650_default_llm-probe";
const PROBE = runMetrics(PROBE_RUN) ?? latestMetrics("llm-probe");
const pct = (v, d = 1) => (v * 100).toFixed(d).replace(".", ",") + NB + "%";

// ---- icons (Lucide, outline 1.75) as SVG ----
const ICON = {
  zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
  sparkles: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  laptop: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M2 20h20"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  gauge: '<path d="M12 14l4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
  route: '<circle cx="6" cy="19" r="3"/><circle cx="18" cy="5" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/>',
  refresh: '<path d="M21 12a9 9 0 0 1-15.5 6.3L3 16"/><path d="M3 12a9 9 0 0 1 15.5-6.3L21 8"/><path d="M21 3v5h-5M3 21v-5h5"/>',
  message: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
};
function icon(name, color) {
  if (process.env.NOSVG) return "image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 24 24" fill="none" stroke="#${color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">${ICON[name]}</svg>`;
  return "image/svg+xml;base64," + Buffer.from(svg).toString("base64");
}

// ---- presentation + layouts ----
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "BankCascade team";
pres.title = "BankCascade — cascade calibrée pour les messages bancaires";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };

const logoMark = (x, y, s = 1) => [
  { rect: { x: x, y: y, w: 0.26 * s, h: 0.07 * s, fill: { color: C.tealDeep }, rectRadius: 0.035 * s } },
  { rect: { x: x + 0.07 * s, y: y + 0.11 * s, w: 0.26 * s, h: 0.07 * s, fill: { color: C.teal }, rectRadius: 0.035 * s } },
  { rect: { x: x + 0.14 * s, y: y + 0.22 * s, w: 0.26 * s, h: 0.07 * s, fill: { color: C.tealLight }, rectRadius: 0.035 * s } },
];
const roundRect = (o) => ({ rect: o });

pres.defineSlideMaster({
  title: "BC_CONTENT",
  background: { color: C.canvas },
  objects: [
    { image: { x: M, y: 6.9, w: 0.36, h: 0.36, data: "image/svg+xml;base64," + fs.readFileSync(path.join(ROOT, "design/logo-mark.svg")).toString("base64") } },
    { text: { text: "BankCascade", options: { x: M + 0.5, y: 6.9, w: 2, h: 0.36, fontFace: FONT, fontSize: 11, color: C.muted, bold: true, margin: 0, valign: "middle" } } },
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.82, w: 10.6, h: 0.8, fontFace: FONT, fontSize: 28, bold: true, color: C.text, margin: 0, valign: "top" }, text: "" } },
  ],
  slideNumber: { x: 12.25, y: 6.92, w: 0.5, h: 0.32, fontFace: FONT, fontSize: 11, color: C.muted, align: "right" },
});
pres.defineSlideMaster({ title: "BC_DARK", background: { color: C.navy }, objects: [] });
pres.defineSlideMaster({ // section dividers: like BC_CONTENT, without the title placeholder
  title: "BC_DIVIDER",
  background: { color: C.canvas },
  objects: [
    { image: { x: M, y: 6.9, w: 0.36, h: 0.36, data: "image/svg+xml;base64," + fs.readFileSync(path.join(ROOT, "design/logo-mark.svg")).toString("base64") } },
    { text: { text: "BankCascade", options: { x: M + 0.5, y: 6.9, w: 2, h: 0.36, fontFace: FONT, fontSize: 11, color: C.muted, bold: true, margin: 0, valign: "middle" } } },
  ],
  slideNumber: { x: 12.25, y: 6.92, w: 0.5, h: 0.32, fontFace: FONT, fontSize: 11, color: C.muted, align: "right" },
});

// ---- element helpers (each returns a draw(slide, dx, dy) function) ----
const el = (draw, flags = {}) => Object.assign({ draw }, flags);
// pptxgenjs reads a text margin array as [left, right, bottom, top] (points), not CSS order.
// pad() takes CSS order (top, right, bottom, left) and returns what pptxgenjs expects.
const pad = (t, r = t, b = t, l = r) => [l, r, b, t];
// Table cell margins are in INCHES when margin[0] < 1 (points otherwise) — always pass inches.
const CELL_PAD_IN = [0.04, 0.12, 0.04, 0.12];

function text(str, o, flags) {
  return el((s, dx = 0, dy = 0) => s.addText(str, {
    isTextBox: true, fontFace: FONT, color: C.text, margin: 0, valign: "top", ...o, x: o.x + dx, y: o.y + dy,
  }), flags);
}
function shape(type, o, flags) {
  return el((s, dx = 0, dy = 0) => s.addShape(type, { ...o, x: o.x + dx, y: o.y + dy }), flags);
}
function image(data, o, flags) {
  return el((s, dx = 0, dy = 0) => s.addImage({ data, ...o, x: o.x + dx, y: o.y + dy }), flags);
}
// A card is one rounded rectangle carrying its own text, so it morphs as a single object.
function card(runs, o, flags) {
  return el((s, dx = 0, dy = 0) => s.addText(runs, {
    shape: pres.ShapeType.roundRect, rectRadius: 0.12, fill: { color: C.surface }, line: { color: C.border, width: 0.75 },
    fontFace: FONT, color: C.text, margin: pad(12, 14), valign: "top", ...o, x: o.x + dx, y: o.y + dy,
  }), flags);
}

// ---- persistent pieces ----
const ROUTES = [
  { key: "s1", color: C.s1, icon: "zap", label: "Modèle rapide" },
  { key: "llm", color: C.llm, icon: "sparkles", label: "LLM" },
  { key: "hum", color: C.hum, icon: "user", label: "Revue humaine" },
];
// Mini pipeline, top-right of every content slide; `on` = highlighted route keys.
function miniPipeline(on = []) {
  const out = [];
  ROUTES.forEach((r, i) => {
    const x = 11.55 + i * 0.42, y = 0.42, sz = 0.3;
    const lit = on.includes(r.key);
    out.push(shape(pres.ShapeType.roundRect, { x, y, w: sz, h: sz, rectRadius: 0.08, fill: { color: r.color, transparency: lit ? 0 : 70 }, line: { type: "none" }, objectName: `!!node-${r.key}` }));
    out.push(image(icon(r.icon, "FFFFFF"), { x: x + 0.07, y: y + 0.07, w: sz - 0.14, h: sz - 0.14, transparency: lit ? 0 : 40, objectName: `!!icon-${r.key}` }));
  });
  return out;
}
function kicker(num, part, speaker) {
  return [
    text(`${num} · ${part.toUpperCase()}`, { x: M, y: 0.45, w: 8, h: 0.3, fontSize: 12, bold: true, color: C.tealStrong, charSpacing: 1.5, objectName: "!!kicker" }),
    text([{ text: `Partie ${parseInt(num, 10)} · `, options: { color: C.muted } }, { text: speaker, options: { bold: true, color: C.text2 } }],
      { x: 9.9, y: 6.92, w: 2.2, h: 0.32, fontSize: 11, align: "right", valign: "middle", objectName: "!!speaker" }),
  ];
}
function check(ok) { // ✓ / ✗ / ~ glyph as text with design colours
  const map = { y: ["✓", C.tealStrong], n: ["✗", C.muted], m: ["~", C.llmText] };
  const [g, col] = map[ok];
  return { text: g, options: { color: col, bold: true, fontSize: 18, align: "center" } };
}

// Section divider (pattern from the Analyse Numérique deck): the route nodes are the fixed hero
// anchor — same place as on the title slide and on every divider — while only the part changes.
function divider(num, title, speaker, note) {
  return {
    layout: "BC_DIVIDER", notes: note,
    els: [
      text(`PARTIE ${num}`, { x: M, y: 2.2, w: 7.5, h: 0.45, fontSize: 16, bold: true, color: C.tealStrong, charSpacing: 2, objectName: "!!kicker" }),
      text(title, { x: M, y: 2.7, w: 8.3, h: 2.0, fontSize: 48, bold: true, color: C.text, valign: "top", objectName: "!!hero" }),
      text([{ text: "Présenté par ", options: { color: C.muted } }, { text: speaker, options: { bold: true, color: C.text2 } }],
        { x: M, y: 4.85, w: 7, h: 0.4, fontSize: 16, objectName: "!!speaker" }),
      ...ROUTES.flatMap((r, i) => {
        const x = 9.35 + i * 1.15, y = 2.65 + i * 0.75, sz = 0.9;
        return [
          shape(pres.ShapeType.roundRect, { x, y, w: sz, h: sz, rectRadius: 0.22, fill: { color: r.color }, line: { type: "none" }, objectName: `!!node-${r.key}` }),
          image(icon(r.icon, "FFFFFF"), { x: x + 0.22, y: y + 0.22, w: sz - 0.44, h: sz - 0.44, objectName: `!!icon-${r.key}` }),
        ];
      }),
    ],
  };
}

// =====================================================================================
// SLIDES — each: { layout, title, notes, els: [...] }
// =====================================================================================
const slides = [];

// 1 — Titre [A]
slides.push({
  layout: "BC_DARK", notes: "[A · 0:20] Bonjour. Nous présentons BankCascade : un système qui classe les messages des clients d'une banque en combinant un petit modèle rapide, un grand modèle de langage, et un humain quand aucun des deux n'est sûr.",
  els: [
    ...logoMark(M, 0.62, 1.4).map((o) => shape(pres.ShapeType.roundRect, { ...o.rect, line: { type: "none" } })),
    text([{ text: "Bank", options: { color: "FFFFFF" } }, { text: "Cascade", options: { color: C.teal, bold: true } }], { x: M + 0.75, y: 0.58, w: 4, h: 0.5, fontSize: 22, valign: "middle", objectName: "!!brand" }),
    text("Une cascade calibrée pour classer les messages des clients bancaires", { x: M, y: 2.0, w: 8.2, h: 2.2, fontSize: 40, bold: true, color: "FFFFFF", valign: "bottom", objectName: "!!hero" }),
    text("Modèle rapide → LLM → humain : rapide quand c'est possible, prudent quand il le faut.", { x: M, y: 4.45, w: 7.8, h: 0.8, fontSize: 18, color: "CBD3DE" }),
    text("Mini-projet IA · Novembre 2026", { x: M, y: 6.55, w: 5, h: 0.35, fontSize: 13, color: C.slateOnDark }),
    text("Prénom A · Prénom B", { x: 7.5, y: 6.55, w: 5.23, h: 0.35, fontSize: 13, color: C.slateOnDark, align: "right" }),
    // big route nodes on the right; they become the mini pipeline on the next slides (Morph)
    ...ROUTES.flatMap((r, i) => {
      const x = 9.35 + i * 1.15, y = 2.65 + i * 0.75, sz = 0.9;
      return [
        shape(pres.ShapeType.roundRect, { x, y, w: sz, h: sz, rectRadius: 0.22, fill: { color: r.color }, line: { type: "none" }, objectName: `!!node-${r.key}` }),
        image(icon(r.icon, "FFFFFF"), { x: x + 0.22, y: y + 0.22, w: sz - 0.44, h: sz - 0.44, objectName: `!!icon-${r.key}` }),
      ];
    }),
  ],
});

// 2 — Introduction [A]
const BUBBLES = [
  ["« Ma carte n'est toujours pas arrivée. »", "card_arrival"],
  ["« Pourquoi ai-je payé des frais pour ce retrait ? »", "cash_withdrawal_charge"],
  ["« Quelqu'un a utilisé ma carte sans mon accord. »", "card_payment_not_recognised  ou  compromised_card ?"],
];
slides.push({
  layout: "BC_CONTENT", title: "Chaque jour, des milliers de messages à orienter",
  notes: "[A · 0:35] Une banque reçoit chaque jour des milliers de messages écrits. Pour répondre, il faut d'abord reconnaître l'intention du client. Certains messages sont simples ; d'autres hésitent entre deux intentions proches, comme le troisième. Nous utilisons BANKING77 : 13 083 vrais messages, 77 intentions.",
  els: [
    ...kicker("01", "Introduction", "A"), ...miniPipeline([]),
    ...BUBBLES.map(([msg, lab], i) => card([
      { text: msg, options: { fontSize: 18, italic: true, color: C.text, breakLine: true } },
      { text: "→ " + lab, options: { fontSize: 13, fontFace: MONO, color: i === 2 ? C.llmText : C.text2, paraSpaceBefore: 6 } },
    ], { x: M, y: 2.0 + i * 1.45, w: 7.3, h: 1.15, valign: "middle", margin: pad(10, 18), objectName: `!!bubble-${i}` }, { enter: "right" })),
    text([{ text: "77", options: { fontSize: 96, bold: true, color: C.teal, breakLine: true } },
      { text: "intentions bancaires", options: { fontSize: 20, bold: true, color: C.text, breakLine: true } },
      { text: `13${NB}083 messages réels · BANKING77`, options: { fontSize: 14, color: C.text2 } }],
    { x: 8.7, y: 2.2, w: 4.0, h: 3.0, objectName: "!!big77" }, { enter: "right" }),
  ],
});

// 3 — Problématique [A]
slides.push({
  layout: "BC_CONTENT", title: "Deux options, chacune avec son défaut",
  notes: "[A · 0:35] Deux options. Un petit modèle spécialisé : rapide et presque gratuit, mais il se trompe parfois avec assurance. Un grand modèle de langage : meilleur sur les cas ambigus, mais lent et coûteux. Notre question : la qualité du LLM là où elle compte, le coût du petit modèle partout ailleurs.",
  els: [
    ...kicker("02", "Problématique", "A"), ...miniPipeline(["s1", "llm"]),
    card([
      { text: "Petit modèle spécialisé", options: { fontSize: 20, bold: true, color: C.s1Text, breakLine: true } },
      { text: "DistilBERT, entraîné sur nos données", options: { fontSize: 13, color: C.text2, breakLine: true } },
      { text: `✓  Rapide : ~20${NB}ms par message`, options: { fontSize: 17, paraSpaceBefore: 10, breakLine: true } },
      { text: "✓  Presque gratuit à faire tourner", options: { fontSize: 17, paraSpaceBefore: 10, breakLine: true } },
      { text: "✗  Se trompe parfois avec assurance", options: { fontSize: 17, paraSpaceBefore: 10, color: C.humText } },
    ], { x: M, y: 1.95, w: 5.8, h: 2.55, margin: pad(16, 18), fill: { color: C.s1Tint }, line: { color: C.s1Tint }, objectName: "!!opt-s1" }, { enter: "right" }),
    card([
      { text: "Grand modèle de langage (LLM)", options: { fontSize: 20, bold: true, color: C.llmText, breakLine: true } },
      { text: "Qwen2.5 7B, exécuté en local", options: { fontSize: 13, color: C.text2, breakLine: true } },
      { text: "✓  Raisonne sur les cas ambigus", options: { fontSize: 17, paraSpaceBefore: 10, breakLine: true } },
      { text: `✗  Lent : ~7${NB}s par message (notre portable)`, options: { fontSize: 17, paraSpaceBefore: 10, color: C.humText, breakLine: true } },
      { text: "✗  Coûteux à grande échelle", options: { fontSize: 17, paraSpaceBefore: 10, color: C.humText } },
    ], { x: 6.93, y: 1.95, w: 5.8, h: 2.55, margin: pad(16, 18), fill: { color: C.llmTint }, line: { color: C.llmTint }, objectName: "!!opt-llm" }, { enter: "right" }),
    card([{ text: "Problématique", options: { bold: true, color: C.tealStrong, fontSize: 13, breakLine: true } },
      { text: "Comment obtenir la qualité du LLM sur les cas difficiles, au coût du petit modèle sur les cas faciles — sans jamais forcer une réponse quand personne n'est sûr ?", options: { fontSize: 19, bold: true, color: C.text } }],
    { x: M, y: 4.85, w: 12.13, h: 1.5, margin: pad(14, 18), valign: "middle", fill: { color: C.tealTint }, line: { color: C.tealTint }, objectName: "!!question" }, { enter: "right" }),
  ],
});

slides.push(divider("03", "Choix du sujet et état de l'art", "Prénom B", "[B · 0:03] (Passage de parole.) Pourquoi ce sujet, et comment il a été abordé avant nous."));

// 4 — Choix du sujet [B]
slides.push({
  layout: "BC_CONTENT", title: "Pourquoi ce sujet ?",
  notes: "[B · 0:50] Pourquoi ce sujet : il est concret — c'est un vrai besoin des services clients ; il est mesurable — BANKING77 est public, avec 77 intentions très fines ; et il est faisable en une semaine sur un portable, sans budget. Les intentions proches, comme « carte arrivée » et « délai de livraison », créent exactement le mélange de cas faciles et difficiles qu'une cascade exploite.",
  els: [
    ...kicker("03", "Choix du sujet", "B"), ...miniPipeline([]),
    ...[
      ["message", "Concret", "Orienter les messages clients est un vrai besoin des banques, y compris en Tunisie."],
      ["database", "Mesurable", `BANKING77 : 13${NB}083 messages publics, 77 intentions fines, licence CC BY 4.0.`],
      ["laptop", "Faisable", "Un portable suffit : DistilBERT + LLM local (Ollama), 0 € de budget."],
    ].flatMap(([ic, h, body], i) => {
      const x = M + i * 4.13, y = 1.95;
      return [
        card([{ text: h, options: { fontSize: 20, bold: true, breakLine: true } }, { text: body, options: { fontSize: 15, color: C.text2 } }],
          { x, y, w: 3.87, h: 2.35, margin: pad(62, 18, 14, 18), objectName: `!!why-${i}` }, { enter: "right" }),
        image(icon(ic, C.tealStrong), { x: x + 0.25, y: y + 0.25, w: 0.5, h: 0.5, objectName: `!!why-ic-${i}` }, { enter: "right" }),
      ];
    }),
    card([
      { text: "Deux intentions voisines", options: { fontSize: 13, bold: true, color: C.tealStrong, breakLine: true } },
      { text: "« Je l'attends toujours, ma carte ? »  → ", options: { fontSize: 16, italic: true, paraSpaceBefore: 6 } },
      { text: "card_arrival", options: { fontSize: 15, fontFace: MONO, color: C.s1Text, breakLine: true } },
      { text: "« J'ai besoin de ma carte rapidement. »  → ", options: { fontSize: 16, italic: true, paraSpaceBefore: 6 } },
      { text: "card_delivery_estimate", options: { fontSize: 15, fontFace: MONO, color: C.s1Text } },
    ], { x: M, y: 4.65, w: 12.13, h: 1.45, margin: pad(12, 18), valign: "middle", fill: { color: C.subtle }, line: { color: C.subtle }, objectName: "!!pair" }, { enter: "right" }),
  ],
});

// 5 — État de l'art [B]  — carousel (one approach centred, neighbours peeking at the edges),
// then the five regroup into a row next to "Notre angle" (Morph patterns from the Analyse Numérique deck).
const SOTA = [
  ["Savoir s'abstenir", "Prédiction sélective", "Chow 1970 · Geifman & El-Yaniv 2017", "Le seuil τ : le modèle rapide ne répond que s'il est assez sûr.", ["s1"]],
  ["Savoir déléguer", "Learning to defer", "Madras 2018 · Mozannar & Sontag 2020", "La file de revue humaine quand ni S1 ni le LLM ne sont fiables.", ["hum"]],
  ["Croire sa confiance", "Calibration (temperature scaling)", "Guo et al. 2017", "La température T rend la confiance de S1 comparable à τ.", ["s1"]],
  ["Économiser le LLM", "Cascades et routage de LLM", "FrugalGPT 2023 · RouteLLM 2024", "Le LLM n'est appelé que pour ~25 % des messages.", ["llm"]],
  ["Apprendre des cas durs", "Apprentissage actif, LLM annotateurs", "Settles 2009 · Gilardi 2023", "Les cas difficiles étiquetés par le LLM réentraînent S1.", ["s1", "llm"]],
];
function sotaCard(i, slot) {
  const [pb, method, refs, ours] = SOTA[i];
  // slot: 0 centre · -1/+1 peeking at the edges · beyond: waiting off-slide · "row": regrouped
  const geo = slot === "row" ? { x: M + i * 2.46, y: 1.95, w: 2.3, h: 2.2 }
    : slot === 0 ? { x: 3.17, y: 1.85, w: 7.0, h: 3.85 }
    : slot === -1 ? { x: -3.65, y: 2.45, w: 4.3, h: 2.65 }
    : slot === 1 ? { x: 12.68, y: 2.45, w: 4.3, h: 2.65 }
    : { x: slot < 0 ? -9.5 : 18.5, y: 2.45, w: 4.3, h: 2.65 };
  const big = slot === 0, small = slot === "row";
  return card([
    { text: pb, options: { fontSize: big ? 16 : 12, bold: true, color: C.tealStrong, breakLine: true } },
    { text: method, options: { fontSize: big ? 30 : small ? 15 : 18, bold: true, breakLine: true, paraSpaceBefore: big ? 6 : 2 } },
    { text: refs, options: { fontSize: big ? 15 : 11, color: C.text2, breakLine: true, paraSpaceBefore: big ? 4 : 2 } },
    ...(big ? [{ text: " ", options: { fontSize: 10, breakLine: true } },
      { text: "Dans BankCascade : ", options: { fontSize: 17, bold: true, color: C.text } }, { text: ours, options: { fontSize: 17, color: C.text } }] : []),
  ], { ...geo, margin: big ? pad(22, 26) : pad(12, 14), valign: big ? "middle" : "top", objectName: `!!sota-${i}` });
}
SOTA.forEach((item, k) => {
  slides.push({
    layout: "BC_CONTENT", title: "Comment ce problème a été abordé",
    notes: [
      "[B · 0:12] Notre problème se décompose en cinq sous-problèmes déjà étudiés. D'abord, savoir s'abstenir quand on n'est pas sûr : la prédiction sélective. Chez nous, c'est le seuil τ.",
      "[B · 0:10] Ensuite, savoir déléguer à un expert : le learning to defer. Chez nous, c'est la file de revue humaine.",
      "[B · 0:10] Savoir si sa confiance est fiable : la calibration, ici par mise à l'échelle de température.",
      "[B · 0:10] Économiser un LLM coûteux : les cascades et le routage, comme FrugalGPT ou RouteLLM.",
      "[B · 0:10] Et apprendre des cas difficiles : l'apprentissage actif, aujourd'hui avec des LLM comme annotateurs.",
    ][k],
    els: [
      ...kicker("04", "État de l'art", "B"), ...miniPipeline(item[4]),
      ...SOTA.map((_, i) => sotaCard(i, i - k)),
      text(`${k + 1} / ${SOTA.length}`, { x: 5.67, y: 5.9, w: 2, h: 0.35, fontSize: 13, color: C.muted, align: "center", objectName: "!!sota-count" }),
    ],
  });
});
slides.push({
  layout: "BC_CONTENT", title: "Comment ce problème a été abordé",
  notes: "[B · 0:10] Chacune de ces approches résout une partie du problème. Notre angle : les combiner toutes les cinq, avec un petit modèle en premier — pas un LLM — et un humain en dernier.",
  els: [
    ...kicker("04", "État de l'art", "B"), ...miniPipeline(["s1", "llm", "hum"]),
    ...SOTA.map((_, i) => sotaCard(i, "row")),
    card([{ text: "Notre angle", options: { fontSize: 14, bold: true, color: C.tealStrong, breakLine: true } },
      { text: "Combiner les cinq, avec un petit modèle (pas un LLM) en premier et un humain en dernier.", options: { fontSize: 22, bold: true } }],
    { x: M, y: 4.5, w: 12.13, h: 1.5, margin: pad(14, 22), valign: "middle", fill: { color: C.tealTint }, line: { color: C.tealTint }, objectName: "!!angle" }, { enter: "right" }),
  ],
});

slides.push(divider("05", "Étude comparative et notre solution", "Prénom A", "[A · 0:03] (Passage de parole.) Comparons les approches, puis voyons notre solution."));

// 6 — Étude comparative [A]
const CRIT = ["Coût", "Latence", "Sait s'abstenir", "Sans données d'expert", "Décision expliquée", "S'améliore"];
const APPROACHES = [
  ["Petit modèle seul", ["y", "y", "n", "y", "m", "n"]],
  ["LLM seul", ["n", "n", "m", "y", "m", "n"]],
  ["Routage appris (RouteLLM, defer)", ["y", "y", "y", "n", "m", "n"]],
  ["Cascade calibrée + humain (nous)", ["y", "y", "y", "y", "y", "y"]],
];
slides.push({
  layout: "BC_CONTENT", title: "Avantages et inconvénients de chaque approche",
  notes: "[A · 0:40] Comparons. Le petit modèle seul est rapide mais ne sait pas dire « je ne sais pas ». Le LLM seul est lent et cher. Le routage appris demande des données d'experts. Notre cascade garde la vitesse du petit modèle, s'abstient grâce à la file humaine, explique chaque décision et s'améliore avec la boucle. Sa précision se mesure : c'est la partie expérimentale.",
  els: [
    ...kicker("05", "Étude comparative", "A"), ...miniPipeline(["s1", "llm", "hum"]),
    el((s, dx = 0, dy = 0) => {
      const head = [{ text: "Approche", options: { bold: true, color: C.text2, fill: { color: C.subtle } } },
        ...CRIT.map((c) => ({ text: c, options: { bold: true, color: C.text2, align: "center", fill: { color: C.subtle } } }))];
      const rows = APPROACHES.map(([name, marks], ri) => {
        const ours = ri === APPROACHES.length - 1;
        const fill = { color: ours ? C.tealTint : C.surface };
        return [{ text: name, options: { bold: ours, color: ours ? C.tealStrong : C.text, fill } },
          ...marks.map((m) => ({ ...check(m), options: { ...check(m).options, fill } }))];
      });
      s.addTable([head, ...rows], {
        x: M + dx, y: 1.95 + dy, w: 12.13, colW: [3.73, 1.4, 1.4, 1.4, 1.4, 1.4, 1.4], rowH: [0.85, 0.62, 0.62, 0.62, 0.62],
        fontFace: FONT, fontSize: 14, color: C.text, valign: "middle", border: { type: "solid", color: C.border, pt: 0.75 },
        margin: CELL_PAD_IN, objectName: "!!compare",
      });
    }, { enter: "right" }),
    text([{ text: "✓ ", options: { color: C.tealStrong, bold: true } }, { text: "oui   ", options: { color: C.text2 } },
      { text: "~ ", options: { color: C.llmText, bold: true } }, { text: "partiellement   ", options: { color: C.text2 } },
      { text: "✗ ", options: { color: C.muted, bold: true } }, { text: "non   ·   la précision n'est pas comparée ici : elle se mesure (partie 6)", options: { color: C.text2 } }],
    { x: M, y: 5.55, w: 12.13, h: 0.4, fontSize: 13 }),
  ],
});

// 7 — Notre solution [A]  (the mini pipeline grows into the big diagram via Morph)
slides.push({
  layout: "BC_CONTENT", title: "Notre solution : une cascade calibrée",
  notes: "[A · 0:30] Notre solution en une image : le modèle rapide d'abord ; s'il hésite, le LLM ; si personne n'est sûr, un conseiller. Et les cas difficiles réentraînent le modèle rapide, tour après tour. Suivons un message pour voir chaque étape.",
  els: [
    ...kicker("05", "Étude comparative", "A"),
    ...ROUTES.flatMap((r, i) => {
      const x = M + i * 4.25, y = 2.35, sz = 1.25;
      return [
        shape(pres.ShapeType.roundRect, { x, y, w: sz, h: sz, rectRadius: 0.28, fill: { color: r.color }, line: { type: "none" }, objectName: `!!node-${r.key}` }),
        image(icon(r.icon, "FFFFFF"), { x: x + 0.3, y: y + 0.3, w: sz - 0.6, h: sz - 0.6, objectName: `!!icon-${r.key}` }),
      ];
    }),
    ...[
      ["Modèle rapide", "DistilBERT · ~20 ms", "Accepte si confiance calibrée ≥ τ"],
      ["LLM", "Qwen2.5 7B · local", "Choisit parmi les 5 propositions (JSON contraint)"],
      ["Revue humaine", "file d'attente", "Si réponse invalide, « aucune » ou peu sûre"],
    ].map(([h, sub, rule], i) => text([
      { text: h, options: { fontSize: 18, bold: true, breakLine: true } },
      { text: sub, options: { fontSize: 13, color: C.text2, breakLine: true } },
      { text: rule, options: { fontSize: 14, color: C.text } }],
    { x: M + i * 4.25, y: 3.85, w: 3.6, h: 1.3, align: "left", objectName: `!!node-label-${i}` }, { enter: "right" })),
    ...[0, 1].map((i) => shape(pres.ShapeType.line, { x: M + 1.45 + i * 4.25, y: 2.97, w: 2.6, h: 0, line: { color: C.borderStrong, width: 2, endArrowType: "triangle" }, objectName: `!!arrow-${i}` })),
    text(`confiance < τ`, { x: M + 1.45, y: 2.55, w: 2.6, h: 0.3, fontSize: 12, fontFace: MONO, color: C.text2, align: "center" }),
    text(`non fiable`, { x: M + 1.45 + 4.25, y: 2.55, w: 2.6, h: 0.3, fontSize: 12, fontFace: MONO, color: C.text2, align: "center" }),
    card([{ text: "Boucle d'apprentissage   ", options: { bold: true, color: C.tealStrong, fontSize: 14 } },
      { text: "les cas difficiles étiquetés avec assurance par le LLM réentraînent le modèle rapide ; τ est recalibré à chaque tour.", options: { fontSize: 15 } }],
    { x: M, y: 5.45, w: 12.13, h: 0.95, margin: pad(10, 18), fill: { color: C.tealTint }, line: { color: C.tealTint }, valign: "middle", objectName: "!!loop" }, { enter: "right" }),
  ],
});

// 7b–7d — "Suivons un message": camera zoom into the pipeline (inspired by the Spa track zooms
// of the Analyse Numérique deck). The big !!node-* objects of slide 7 are re-drawn scaled and
// panned, so Morph moves the camera; the off-centre nodes peek in from the edges.
const EXAMPLES = (() => {
  const f = path.join(ROOT, "app/web/data/examples.json");
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : [];
})();
const EX = EXAMPLES.find((e) => e.kind === "rescue") || {
  text: "Will you reinstate my PIN?", gold: "pin_blocked",
  trace: { s1_topk: ["get_physical_card", "change_pin", "pin_blocked", "lost_or_stolen_card", "atm_support"], s1_probs: [0.448, 0.437, 0.084, 0.002, 0.001], s1_conf: 0.448,
    llm_label: "pin_blocked", llm_candidates: ["pin_blocked", "get_physical_card", "change_pin", "atm_support", "lost_or_stolen_card"], llm_rationale: "The customer is asking to reinstate their PIN, which implies it was blocked or locked." },
};
const TAU = (() => {
  const f = path.join(ROOT, "app/web/data/meta.json");
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")).tau : 0.936;
})();
const FUSION_W = 0.5;
const exFusion = (() => {
  const t = EX.trace, j = t.s1_topk.indexOf(t.llm_label);
  if (j < 0) return t.s1_topk[0];
  return t.llm_label === t.s1_topk[0] || t.s1_probs[j] + FUSION_W > t.s1_probs[0] ? t.llm_label : t.s1_topk[0];
})();

// pipeline geometry of slide 7, transformed: X = ox + s·x, Y = oy + s·y
function pipeline(s, ox, oy, litArrows = []) {
  const out = [];
  ROUTES.forEach((r, i) => {
    const x = ox + s * (M + i * 4.25), y = oy + s * 2.35, sz = 1.25 * s;
    out.push(shape(pres.ShapeType.roundRect, { x, y, w: sz, h: sz, rectRadius: 0.28 * s, fill: { color: r.color }, line: { type: "none" }, objectName: `!!node-${r.key}` }));
    out.push(image(icon(r.icon, "FFFFFF"), { x: x + 0.3 * s, y: y + 0.3 * s, w: sz - 0.6 * s, h: sz - 0.6 * s, objectName: `!!icon-${r.key}` }));
  });
  [0, 1].forEach((i) => out.push(shape(pres.ShapeType.line, {
    x: ox + s * (M + 1.45 + i * 4.25), y: oy + s * 2.97, w: s * 2.6, h: 0,
    line: { color: litArrows.includes(i) ? (i === 0 ? C.llm : C.hum) : C.borderStrong, width: 2 * Math.min(s, 1.5), endArrowType: "triangle" }, objectName: `!!arrow-${i}`,
  })));
  return out;
}
const msgBubble = (x, y, w = 4.6) => card([{ text: `« ${EX.text} »`, options: { fontSize: 18, italic: true } }],
  { x, y, w, h: 0.62, valign: "middle", margin: pad(8, 16), fill: { color: C.surface }, line: { color: C.borderStrong, width: 1 }, objectName: "!!msg" });

slides.push({
  layout: "BC_CONTENT", title: "Suivons un message : le modèle rapide",
  notes: `[A · 0:15] Suivons un vrai message du jeu de test : « ${EX.text} ». Le modèle rapide propose ${EX.trace.s1_topk[0]} avec une confiance calibrée de ${pct(EX.trace.s1_conf)} — bien en dessous du seuil τ = ${pct(TAU)}. Il hésite entre plusieurs intentions : le message est escaladé.`,
  els: [
    ...kicker("05", "Étude comparative", "A"),
    ...pipeline(1.6, 1.04, -2.01),
    msgBubble(4.45, 1.72, 4.1),
    card([{ text: "Propositions du modèle rapide (confiance calibrée)", options: { fontSize: 12, bold: true, color: C.text2, breakLine: true } },
      ...EX.trace.s1_topk.flatMap((l, i) => [
        { text: l, options: { fontFace: MONO, fontSize: 14, bold: i === 0, color: i === 0 ? C.s1Text : C.text } },
        { text: `   ${pct(EX.trace.s1_probs[i])}`, options: { fontSize: 14, color: C.text2, breakLine: i < 4 } }])],
    { x: M, y: 4.25, w: 5.6, h: 2.35, margin: pad(12, 16), objectName: "!!zoom-detail" }, { enter: "right" }),
    shape(pres.ShapeType.roundRect, { x: 6.7, y: 5.25, w: 6.0, h: 0.22, rectRadius: 0.11, fill: { color: C.border }, line: { type: "none" }, objectName: "!!meter-track" }, { enter: "right" }),
    shape(pres.ShapeType.roundRect, { x: 6.7, y: 5.25, w: Math.max(0.22, 6.0 * EX.trace.s1_conf), h: 0.22, rectRadius: 0.11, fill: { color: C.llm }, line: { type: "none" }, objectName: "!!meter-fill" }, { enter: "right" }),
    shape(pres.ShapeType.rect, { x: 6.7 + 6.0 * TAU - 0.02, y: 5.05, w: 0.04, h: 0.62, fill: { color: C.text }, line: { type: "none" }, objectName: "!!meter-tau" }, { enter: "right" }),
    text(`τ = ${pct(TAU)}`, { x: 6.7 + 6.0 * TAU - 0.8, y: 4.68, w: 1.6, h: 0.3, fontSize: 12, bold: true, align: "center", objectName: "!!meter-tau-lab" }, { enter: "right" }),
    text([{ text: `Confiance ${pct(EX.trace.s1_conf)}`, options: { bold: true, color: C.llmText, fontSize: 18, breakLine: true } },
      { text: "< τ : le modèle rapide hésite → le message part au LLM", options: { fontSize: 14, color: C.text2 } }],
    { x: 6.7, y: 5.75, w: 6.0, h: 0.85, objectName: "!!meter-text" }, { enter: "right" }),
  ],
});

slides.push({
  layout: "BC_CONTENT", title: "Suivons un message : le LLM",
  notes: `[A · 0:15] Le LLM reçoit le message et les 5 propositions, dans un ordre mélangé pour ne pas l'influencer. Il répond en JSON contraint : ${EX.trace.llm_label}, avec une justification d'une phrase. Différent du premier choix du modèle rapide.`,
  els: [
    ...kicker("05", "Étude comparative", "A"),
    ...pipeline(1.6, -2.09, -2.01, [0]),
    msgBubble(7.95, 1.72, 4.2),
    card([{ text: "Le LLM choisit parmi les 5 propositions (ordre mélangé)", options: { fontSize: 12, bold: true, color: C.text2, breakLine: true } },
      ...(EX.trace.llm_candidates.length ? EX.trace.llm_candidates : EX.trace.s1_topk).flatMap((c, i, arr) => [
        { text: c === EX.trace.llm_label ? `▶ ${c}` : `   ${c}`, options: { fontFace: MONO, fontSize: 14, bold: c === EX.trace.llm_label, color: c === EX.trace.llm_label ? C.llmText : C.muted, breakLine: i < arr.length - 1 } }])],
    { x: M, y: 4.25, w: 5.6, h: 2.35, margin: pad(12, 16), objectName: "!!zoom-detail-llm" }, { enter: "right" }),
    card([{ text: "Réponse (JSON contraint)", options: { fontSize: 12, bold: true, color: C.llmText, breakLine: true } },
      { text: EX.trace.llm_label || "aucune", options: { fontFace: MONO, fontSize: 20, bold: true, breakLine: true } },
      { text: EX.trace.llm_rationale ? `« ${EX.trace.llm_rationale} »` : "", options: { fontSize: 14, italic: true, color: C.text2 } }],
    { x: 6.55, y: 4.25, w: 6.18, h: 2.35, margin: pad(12, 18), fill: { color: C.llmTint }, line: { color: C.llmTint }, objectName: "!!llm-answer" }, { enter: "right" }),
  ],
});

slides.push({
  layout: "BC_CONTENT", title: "Suivons un message : la décision",
  notes: `[A · 0:20] Dernière étape : la règle de confiance. Avec la règle de fusion, le choix du LLM reçoit un bonus ; le modèle rapide ne garde sa réponse que s'il est nettement plus sûr. Ici, le LLM l'emporte : ${exFusion}. C'est la bonne intention. Un message coûte environ 75 millisecondes quand le modèle rapide est sûr, quelques secondes quand le LLM intervient.`,
  els: [
    ...kicker("05", "Étude comparative", "A"),
    ...pipeline(1, 0, 0, [0]),
    msgBubble(M, 1.5, 5.2),
    ...[["Auto-confiance", EX.trace.llm_label, "le LLM se dit sûr"], ["Accord", EX.trace.llm_label === EX.trace.s1_topk[0] ? EX.trace.llm_label : null, "il doit confirmer S1"], ["Fusion", exFusion, "S1 arbitre avec un bonus pour le LLM"]]
      .map(([rule, lab, why], i) => card([
        { text: rule.toUpperCase(), options: { fontSize: 11, bold: true, color: i === 2 ? C.tealStrong : C.text2, charSpacing: 1, breakLine: true } },
        { text: lab || "→ conseiller", options: { fontFace: lab ? MONO : FONT, fontSize: 16, bold: true, color: lab ? C.text : C.humText, breakLine: true } },
        { text: why, options: { fontSize: 12, color: C.text2 } }],
      { x: M + i * 4.13, y: 4.55, w: 3.87, h: 1.35, margin: pad(10, 16), fill: { color: i === 2 ? C.tealTint : C.surface }, line: { color: i === 2 ? C.teal : C.border, width: i === 2 ? 1.5 : 0.75 }, objectName: `!!rule-out-${i}` }, { enter: "right" })),
    text([{ text: "Intention réelle : ", options: { color: C.text2 } }, { text: EX.gold, options: { fontFace: MONO, bold: true } }, { text: exFusion === EX.gold ? "   ✓" : "   ✗", options: { bold: true, color: exFusion === EX.gold ? C.tealStrong : C.humText } }],
      { x: M, y: 6.1, w: 8, h: 0.4, fontSize: 15, objectName: "!!gold" }, { enter: "right" }),
  ],
});

slides.push(divider("06", "Partie expérimentale", "Prénom A", "[A · 0:03] Place aux expériences."));

// 8 — Protocole [A]
const SPLITS = [["Entraînement", 6001, C.s1], ["Calibration", 1500, C.teal], ["Flux (4 tours)", 2502, C.llm]];
slides.push({
  layout: "BC_CONTENT", title: "Protocole : rien n'est réglé sur le test",
  notes: "[A · 0:30] Notre protocole. Les données d'entraînement sont découpées en entraînement, calibration — pour régler le seuil, la température et la règle — et un flux pour la boucle. Le test officiel ne sert qu'au rapport. Aucune fuite, rien n'est réglé sur le test, et un message transmis à un humain ne compte jamais comme juste.",
  els: [
    ...kicker("06", "Partie expérimentale", "A"), ...miniPipeline(["s1"]),
    ...(() => {
      const total = 10003, x0 = M, wTot = 8.6, y = 2.25, h = 0.95; let x = x0; const out = [];
      SPLITS.forEach(([name, n, col], i) => {
        const w = (n / total) * wTot;
        out.push(card([{ text: name, options: { bold: true, color: "FFFFFF", fontSize: 14, breakLine: true } }, { text: n.toLocaleString("fr-FR").replace(/\s/g, NB), options: { color: "FFFFFF", fontSize: 13 } }],
          { x, y, w: w - 0.06, h, fill: { color: col }, line: { color: col }, rectRadius: 0.08, margin: pad(8, 12), valign: "middle", objectName: `!!split-${i}` }, { enter: "right" }));
        x += w;
      });
      out.push(card([{ text: "Test officiel", options: { bold: true, color: "FFFFFF", fontSize: 14, breakLine: true } }, { text: `3${NB}080 · rapport seulement`, options: { color: "FFFFFF", fontSize: 13 } }],
        { x: 9.55, y, w: 3.18, h, fill: { color: C.navy }, line: { color: C.navy }, rectRadius: 0.08, margin: pad(8, 12), valign: "middle", objectName: "!!split-test" }, { enter: "right" }));
      out.push(text(`10${NB}003 messages d'entraînement officiels, découpés de façon stratifiée (graine 42)`, { x: M, y: 1.85, w: 8.6, h: 0.3, fontSize: 12, color: C.text2 }));
      return out;
    })(),
    ...[
      ["shield", "Aucune fuite", "Identifiants disjoints vérifiés avant chaque entraînement."],
      ["gauge", "Réglages sur la calibration", "Température T et seuil τ : jamais choisis sur le test."],
      ["user", "Différé ≠ correct", "Un message transmis à un humain ne compte jamais comme juste."],
    ].flatMap(([ic, h, body], i) => {
      const x = M + i * 4.13, y = 3.75;
      return [
        card([{ text: h, options: { fontSize: 17, bold: true, breakLine: true } }, { text: body, options: { fontSize: 14, color: C.text2 } }],
          { x, y, w: 3.87, h: 2.1, margin: pad(58, 18, 12, 18), objectName: `!!rule-${i}` }, { enter: "right" }),
        image(icon(ic, C.tealStrong), { x: x + 0.25, y: y + 0.24, w: 0.45, h: 0.45, objectName: `!!rule-ic-${i}` }, { enter: "right" }),
      ];
    }),
  ],
});

// 9 — Le modèle rapide [A]
const TILES = [
  ["Précision (calibration)", `89,4${NB}%`, `5${NB}400 messages d'entraînement`],
  ["Réponse dans le top-5", `98,2${NB}%`, "candidats envoyés au LLM"],
  ["Latence CPU", `19,8${NB}ms`, "par message, sans GPU"],
  ["Erreur de calibration (ECE)", "0,023", `après calibration (avant${NB}: 0,025)`],
];
slides.push({
  layout: "BC_CONTENT", title: "Le modèle rapide : précis, rapide, déjà bien calibré",
  notes: "[A · 0:25] Le modèle rapide : 89,4 % sur la calibration avec seulement 5 400 exemples d'entraînement ; la bonne réponse est dans ses 5 propositions dans 98 % des cas, et il répond en 20 millisecondes. Entraîné 8 époques, il est déjà presque calibré.",
  els: [
    ...kicker("06", "Partie expérimentale", "A"), ...miniPipeline(["s1"]),
    ...TILES.map(([lab, num, sub], i) => card([
      { text: lab.toUpperCase(), options: { fontSize: 11, bold: true, color: C.text2, charSpacing: 1, breakLine: true } },
      { text: num, options: { fontSize: 44, bold: true, color: i === 0 ? C.s1Text : C.text, breakLine: true } },
      { text: sub, options: { fontSize: 13, color: C.text2 } },
    ], { x: M + i * 3.08, y: 1.95, w: 2.88, h: 2.15, margin: pad(16, 18, 14, 18), objectName: `!!tile-${i}` }, { enter: "right" })),
    card([{ text: "Constat", options: { bold: true, color: C.tealStrong, fontSize: 14, breakLine: true } },
      { text: `Entraîné 8 époques, DistilBERT est déjà presque calibré (T${NB}=${NB}0,99). À 5 époques il était sous-confiant (T${NB}=${NB}0,78) et la calibration divisait l'erreur par 4. Elle reste utile pour garder τ stable quand le modèle est réentraîné.`, options: { fontSize: 15 } }],
    { x: M, y: 4.4, w: 12.13, h: 1.4, margin: pad(12, 18), valign: "middle", fill: { color: C.tealTint }, line: { color: C.tealTint }, objectName: "!!finding" }, { enter: "right" }),
  ],
});

// 10 — Le LLM sur les cas difficiles [A]  (feasibility probe)
slides.push({
  layout: "BC_CONTENT", title: "Le LLM là où le modèle rapide hésite",
  notes: PROBE
    ? `[A · 0:30] D'abord, un test de faisabilité sur les 200 messages de calibration où le modèle rapide est le moins sûr. Le modèle rapide y obtient ${pct(PROBE.s1_accuracy)}. Le LLM, limité à ses 5 propositions, obtient ${pct(PROBE.cand_accuracy)} ; avec les 77 intentions, ${pct(PROBE.full_accuracy)}. Décision selon notre critère : ${PROBE.go ? "GO" : "NO-GO"}. Mais les erreurs sont complémentaires : chacun a raison seul sur ${PROBE.complementarity ? PROBE.complementarity.s1_only_right : "?"} messages, et quand ils sont d'accord ils ont raison à ${PROBE.complementarity ? pct(PROBE.complementarity.accuracy_when_agree) : "?"}. Le LLM apporte donc une information — c'est la règle de confiance qu'il faut améliorer.`
    : "[A · 0:30] Résultat du test de faisabilité (llm-probe) — à compléter.",
  els: [
    ...kicker("06", "Partie expérimentale", "A"), ...miniPipeline(["s1", "llm"]),
    PROBE ? el((s, dx = 0, dy = 0) => s.addChart(pres.ChartType.bar, [{
      name: "Précision", labels: ["Modèle rapide", "LLM · 5 propositions", "LLM · 77 intentions"],
      values: [PROBE.s1_accuracy * 100, PROBE.cand_accuracy * 100, PROBE.full_accuracy * 100],
    }], {
      x: M + dx, y: 1.95 + dy, w: 7.6, h: 4.3, barDir: "col", chartColors: [C.s1, C.teal, C.borderStrong],
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0" %"', dataLabelFontFace: FONT, dataLabelFontSize: 14, dataLabelColor: C.text,
      catAxisLabelFontFace: FONT, catAxisLabelFontSize: 13, catAxisLabelColor: C.text2, valAxisHidden: true,
      valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
      showTitle: true, title: "Précision sur les 200 messages les plus incertains (calibration)", titleFontFace: FONT, titleFontSize: 13, titleColor: C.text2,
      objectName: "!!probe-chart",
    }))  // no off-slide copies for charts: duplicated chart parts made PowerPoint prompt a repair
      : card([{ text: "Résultat en cours — llm-probe", options: { fontSize: 16, color: C.text2 } }], { x: M, y: 1.95, w: 7.6, h: 4.3, fill: { color: C.subtle }, line: { color: C.borderStrong, dashType: "dash" }, align: "center", valign: "middle" }),
    card(PROBE ? [
      { text: "Ce qu'on retient", options: { fontSize: 13, bold: true, color: C.tealStrong, breakLine: true } },
      { text: PROBE.cand_accuracy > PROBE.s1_accuracy ? "Le LLM corrige le modèle rapide sur ses cas difficiles." : "Égalité : le LLM ne fait pas mieux en moyenne…", options: { fontSize: 16, bold: true, breakLine: true } },
      { text: " ", options: { fontSize: 6, breakLine: true } },
      ...(PROBE.complementarity ? [
        { text: `…mais pas sur les mêmes messages : chacun a raison seul sur ${PROBE.complementarity.s1_only_right} messages où l'autre se trompe.`, options: { fontSize: 15, breakLine: true } },
        { text: " ", options: { fontSize: 6, breakLine: true } },
        { text: `Quand les deux sont d'accord : ${pct(PROBE.complementarity.accuracy_when_agree)} de bonnes réponses.`, options: { fontSize: 15, breakLine: true } },
        { text: " ", options: { fontSize: 6, breakLine: true } },
      ] : []),
      { text: `Réponses invalides : ${pct(PROBE.cand_invalid_rate, 0)} (JSON contraint).`, options: { fontSize: 14, color: C.text2, breakLine: true } },
      { text: " ", options: { fontSize: 6, breakLine: true } },
      { text: `Critère prévu : ${PROBE.go ? "GO" : "NO-GO"} → règle de confiance à revoir`, options: { fontSize: 15, bold: true, color: PROBE.go ? C.tealStrong : C.llmText } },
    ] : [{ text: "À compléter", options: { fontSize: 15, color: C.text2 } }],
    { x: 8.5, y: 1.95, w: 4.23, h: 4.3, margin: pad(16, 18), fill: { color: C.tealTint }, line: { color: C.tealTint }, objectName: "!!probe-take" }, { enter: "right" }),
  ],
});

// 11a–c — Cascade vs références: progressive build (Morph): bars keep their names, so earlier
// bars stay in place while new systems slide in. Reads the latest run-static (final run first).
const STATIC = (() => {
  const dir = path.join(ROOT, "results");
  if (!fs.existsSync(dir)) return null;
  const runs = fs.readdirSync(dir).filter((d) => d.endsWith("run-static") && fs.existsSync(path.join(dir, d, "main_table.csv"))).sort();
  const pick = runs.filter((d) => d.includes("_final_")).pop() || runs.pop();
  if (!pick) return null;
  const lines = fs.readFileSync(path.join(dir, pick, "main_table.csv"), "utf8").trim().split(/\r?\n/);
  const head = lines[0].split(",");
  const rows = {};
  for (const ln of lines.slice(1)) {
    const cells = ln.split(",");
    const r = Object.fromEntries(head.map((h, i) => [h, i === 0 ? cells[0] : Number(cells[i])]));
    if (!r.system.includes("[B subsample]")) rows[r.system.split(" ")[0]] = r;
  }
  if (!rows.B) { // B (77 labels) is kept from an earlier run in the final setup (D-018)
    for (const older of runs.slice().reverse()) {
      if (older === pick) continue;
      const t = fs.readFileSync(path.join(dir, older, "main_table.csv"), "utf8").trim().split(/\r?\n/);
      const h0 = t[0].split(",");
      const line = t.find((ln) => ln.startsWith("B LLM-only (full labels),"));
      if (line) { const c = line.split(","); rows.B = Object.fromEntries(h0.map((h, i) => [h, i === 0 ? c[0] : Number(c[i])])); break; }
    }
  }
  return { run: pick, rows };
})();
const SYS_FR = { "A'": "Modèle rapide seul", "B'": "LLM seul · 5 propositions", "B": "LLM seul · 77 intentions",
  "E": "Cascade · auto-confiance", "E''": "Cascade · fusion", "E'": "Cascade · accord" };
function resultBars(codes, highlight = [], fresh = codes, last = false) {
  if (!STATIC) return [];
  const x0 = M + 3.35, wMax = 6.9, lo = 0.6, hi = 1.0;
  return codes.filter((c) => STATIC.rows[c]).flatMap((c, i) => {
    const isNew = fresh.includes(c);
    const id = c.replace(/'/g, "p"); // object names: no apostrophes (they get XML-escaped)
    const enter = isNew ? (last ? "right" : "in") : (last ? "out" : undefined);
    const r = STATIC.rows[c], v = r.accuracy_deferred_wrong, y = 2.05 + i * 0.66;
    const w = Math.max(0.05, ((v - lo) / (hi - lo)) * wMax);
    const color = c === "A'" ? C.s1 : c.startsWith("E") ? (highlight.includes(c) ? C.teal : C.tealLight) : C.borderStrong;
    const extra = c === "E'" ? `  ·  ${pct(r.accuracy_decided)} sur décidés, ${pct(r.deferral_rate, 0)} au conseiller` : "";
    return [
      text(SYS_FR[c], { x: M, y, w: 3.2, h: 0.5, fontSize: 15, bold: highlight.includes(c), align: "right", valign: "middle", objectName: `!!bar-lab-${id}` }, { enter }),
      shape(pres.ShapeType.roundRect, { x: x0, y: y + 0.08, w, h: 0.36, rectRadius: 0.08, fill: { color }, line: { type: "none" }, objectName: `!!bar-${id}` }, { enter }),
      text([{ text: pct(v), options: { bold: true, color: C.text } }, { text: extra, options: { color: C.text2, fontSize: 12 } }],
        { x: x0 + w + 0.12, y, w: 5.5, h: 0.5, fontSize: 15, valign: "middle", objectName: `!!bar-val-${id}` }, { enter }),
    ];
  });
}
const resAxisNote = text("Précision sur le test officiel, message transmis à un conseiller = erreur · barres à partir de 60 %", { x: M, y: 6.25, w: 10, h: 0.3, fontSize: 11, color: C.muted, objectName: "!!bar-axis" });
const R_ = STATIC ? STATIC.rows : {};
slides.push({
  layout: "BC_CONTENT", title: "Le modèle rapide seul est déjà fort",
  notes: STATIC ? `[A · 0:15] Sur le test officiel, le modèle rapide seul atteint ${pct(R_["A'"].accuracy_deferred_wrong)}. Le LLM seul, mesuré sur un sous-échantillon de 770 messages, fait moins bien : ${pct(R_["B'"].accuracy_deferred_wrong)} avec les 5 propositions, ${R_.B ? pct(R_.B.accuracy_deferred_wrong) : "moins encore"} avec les 77 intentions — et il est 40 fois plus lent.` : "[A · 0:15] Résultats à compléter (run-static).",
  els: [...kicker("06", "Partie expérimentale", "A"), ...miniPipeline(["s1"]), ...resultBars(["A'", "B'", "B"]), resAxisNote],
});
slides.push({
  layout: "BC_CONTENT", title: "Ajouter le LLM… ne suffit pas",
  notes: STATIC ? `[A · 0:15] Première cascade : le modèle rapide garde 75 % des messages, le LLM tranche le reste avec la règle d'auto-confiance. Résultat : ${pct(R_.E.accuracy_deferred_wrong)}, pas mieux que le modèle rapide seul. Sur les messages difficiles, le LLM n'a pas raison plus souvent que lui.` : "[A · 0:15] À compléter.",
  els: [...kicker("06", "Partie expérimentale", "A"), ...miniPipeline(["s1", "llm"]), ...resultBars(["A'", "E", "B'", "B"], [], ["E"]), resAxisNote],
});
slides.push({
  layout: "BC_CONTENT", title: "La fusion : meilleure que chacun des deux",
  notes: STATIC ? `[A · 0:25] La clé est la règle de confiance. Avec la fusion, les probabilités du modèle rapide arbitrent la réponse du LLM : ${R_["E''"] ? pct(R_["E''"].accuracy_deferred_wrong) : "—"}, mieux que le modèle rapide seul, sans aucun message transmis à un humain. Si l'on accepte ${R_["E'"] ? pct(R_["E'"].deferral_rate, 0) : "—"} de messages pour un conseiller, la règle d'accord atteint ${R_["E'"] ? pct(R_["E'"].accuracy_decided) : "—"} de bonnes réponses sur ce qui est décidé. Et la cascade coûte environ 90 % de moins que le LLM seul.` : "[A · 0:25] À compléter.",
  els: [...kicker("06", "Partie expérimentale", "A"), ...miniPipeline(["s1", "llm", "hum"]),
    ...resultBars(["A'", "E''", "E", "E'", "B'", "B"], ["E''"], ["E''", "E'"], true), resAxisNote,
    ...(STATIC && R_.B && R_.E ? [card([{ text: "COÛT / LATENCE", options: { fontSize: 11, bold: true, color: C.text2, charSpacing: 1, breakLine: true } },
      { text: `−${Math.round((1 - R_.E.cost_per_1k_usd / R_.B.cost_per_1k_usd) * 100)}${NB}%`, options: { fontSize: 30, bold: true, color: C.tealStrong, breakLine: true } },
      { text: `${(R_.E.latency_mean_ms / 1000).toFixed(1).replace(".", ",")}${NB}s contre ${(R_.B.latency_mean_ms / 1000).toFixed(1).replace(".", ",")}${NB}s (LLM seul)`, options: { fontSize: 13, color: C.text2 } }],
    { x: 10.1, y: 4.35, w: 2.63, h: 1.75, margin: pad(12, 14), fill: { color: C.tealTint }, line: { color: C.tealTint }, objectName: "!!cost-tile" }, { enter: "right" })] : []),
  ],
});

// 12 — Boucle d'apprentissage [A] — one stacked route bar per round (reads the latest run-rounds).
const ROUNDS = (() => {
  const dir = path.join(ROOT, "results");
  if (!fs.existsSync(dir)) return null;
  const runs = fs.readdirSync(dir).filter((d) => d.includes("run-rounds") && fs.existsSync(path.join(dir, d, "rounds.csv"))).sort();
  if (!runs.length) return null;
  const lines = fs.readFileSync(path.join(dir, runs[runs.length - 1], "rounds.csv"), "utf8").trim().split(/\r?\n/);
  const head = lines[0].split(",");
  return lines.slice(1).map((ln) => Object.fromEntries(ln.split(",").map((v, i) => [head[i], Number(v)])));
})();
slides.push({
  layout: "BC_CONTENT", title: "La boucle d'apprentissage : pas de gain, et pourquoi",
  notes: ROUNDS && ROUNDS.length > 1
    ? `[A · 0:30] Après chaque tour, les cas difficiles étiquetés par le LLM réentraînent le modèle rapide, et τ est recalibré. Du tour 0 au tour ${ROUNDS.length - 1}, la précision du modèle rapide est de ${pct(ROUNDS[0].s1_accuracy)} au départ et de ${pct(ROUNDS[ROUNDS.length - 1].s1_accuracy)} à la fin ; la part qu'il garde à précision fixe, de ${pct(ROUNDS[0].s1_coverage_at_target_acc, 0)} puis ${pct(ROUNDS[ROUNDS.length - 1].s1_coverage_at_target_acc, 0)}. ${ROUNDS[ROUNDS.length - 1].selected_cum} cas ont été ajoutés, mais ${pct(ROUNDS[ROUNDS.length - 1].llm_label_noise, 0)} de leurs étiquettes sont fausses : les cas « informatifs » sont justement ceux où le LLM et le modèle rapide ne sont pas d'accord, et là le LLM se trompe une fois sur deux. Résultat honnête : la boucle n'améliore pas le modèle rapide. Il faudrait apprendre des conseillers sur ces désaccords.`
    : "[A · 0:30] À compléter après run-rounds : part des messages traités par le modèle rapide, par le LLM et par un humain, du tour 0 au tour 4.",
  els: [
    ...kicker("06", "Partie expérimentale", "A"), ...miniPipeline(["s1", "llm", "hum"]),
    ...(ROUNDS && ROUNDS.length ? ROUNDS.flatMap((r, i) => {
      const y = 2.0 + i * 0.72, x0 = M + 1.3, wTot = 7.6;
      const s1 = r.s1_coverage, hum = r.deferral_rate, llm = Math.max(0, r.escalation_rate - hum);
      const seg = (x, w, color, label, k) => w > 0.004 ? [card([{ text: w > 0.07 ? label : "", options: { fontSize: 12, bold: true, color: "FFFFFF" } }],
        { x, y, w: Math.max(0.02, w * wTot), h: 0.48, rectRadius: 0.06, margin: pad(0, 6), align: "center", valign: "middle", fill: { color }, line: { color }, objectName: `!!round-${i}-${k}` }, { enter: "right" })] : [];
      return [
        text(`Tour ${r.round}`, { x: M, y, w: 1.2, h: 0.48, fontSize: 15, bold: true, valign: "middle", objectName: `!!round-lab-${i}` }, { enter: "right" }),
        ...seg(x0, s1, C.s1, pct(s1, 0), "s1"), ...seg(x0 + s1 * wTot, llm, C.llm, pct(llm, 0), "llm"), ...seg(x0 + (s1 + llm) * wTot, hum, C.hum, pct(hum, 0), "hum"),
        text([{ text: `${pct(r.cascade_accuracy_deferred_wrong)}`, options: { bold: true } }, { text: `  ·  S1 ${pct(r.s1_accuracy)}`, options: { color: C.text2, fontSize: 12 } }],
          { x: x0 + wTot + 0.15, y, w: 3.2, h: 0.48, fontSize: 15, valign: "middle", objectName: `!!round-val-${i}` }, { enter: "right" }),
      ];
    }).concat([text("Barres : qui décide (modèle rapide · LLM · conseiller) · à droite : précision de la cascade (transmis = erreur) et du modèle rapide seul, sur le test", { x: M, y: 6.0, w: 12, h: 0.3, fontSize: 11, color: C.muted })])
      : [card([{ text: "Résultats en cours — run-rounds", options: { fontSize: 18, bold: true, color: C.text2, breakLine: true } },
        { text: "Répartition S1 / LLM / humain par tour et couverture du modèle rapide à précision fixe", options: { fontSize: 14, color: C.text2 } }],
      { x: M, y: 1.95, w: 12.13, h: 4.4, fill: { color: C.subtle }, line: { color: C.borderStrong, dashType: "dash" }, align: "center", valign: "middle", objectName: "!!rounds" }, { enter: "right" })]),
  ],
});

slides.push(divider("07", "Conclusion et perspectives", "Prénom B", "[B · 0:03] (Passage de parole.) Ce que nous retenons, et la suite."));

// 13 — Forces et limites [B]
const PROS = ["La majorité des messages traités vite et presque gratuitement", "Sait s'abstenir : rien n'est forcé quand personne n'est sûr", "Chaque décision est expliquée : qui, avec quelle confiance, pourquoi", "Protocole sans fuite, réglages hors du test"];
const CONS = ["Un seul jeu de données, en anglais", "Humain simulé, pas de vrai conseiller", `LLM local lent (~7${NB}s par message)`, "Un seul entraînement par système (une graine)"];
slides.push({
  layout: "BC_CONTENT", title: "Notre solution : forces et limites",
  notes: "[B · 0:50] En conclusion, les forces : la majorité des messages est traitée vite et presque gratuitement ; le système sait s'abstenir ; chaque décision est expliquée ; et le protocole est rigoureux. Les limites : un seul jeu de données en anglais, un humain simulé, un LLM local lent, et une seule graine d'entraînement.",
  els: [
    ...kicker("07", "Conclusion et perspectives", "B"), ...miniPipeline([]),
    card([{ text: "Forces", options: { fontSize: 20, bold: true, color: C.tealStrong, breakLine: true } },
      ...PROS.map((p, i) => ({ text: p, options: { fontSize: 17, bullet: { characterCode: "2713", indent: 24 }, breakLine: i < PROS.length - 1, paraSpaceBefore: 14 } }))],
    { x: M, y: 1.95, w: 5.95, h: 4.1, margin: pad(20, 22), fill: { color: C.tealTint }, line: { color: C.tealTint }, objectName: "!!pros" }, { enter: "right" }),
    card([{ text: "Limites", options: { fontSize: 20, bold: true, color: C.text, breakLine: true } },
      ...CONS.map((p, i) => ({ text: p, options: { fontSize: 17, color: C.text, bullet: { characterCode: "2717", indent: 24 }, breakLine: i < CONS.length - 1, paraSpaceBefore: 14 } }))],
    { x: 6.78, y: 1.95, w: 5.95, h: 4.1, margin: pad(20, 22), fill: { color: C.subtle }, line: { color: C.subtle }, objectName: "!!cons" }, { enter: "right" }),
  ],
});

// 14 — Perspectives [B]
const PERSP = [
  ["Un seul jeu, en anglais", "Messages tunisiens (derja, arabizi, français) via traduction puis cascade"],
  ["Humain simulé", "Vrais conseillers : mesurer le coût et l'erreur de la revue"],
  ["Un seuil pour toutes les intentions", "Seuils stricts pour les intentions sensibles (carte volée, paiement non reconnu)"],
  ["Confiance auto-déclarée du LLM", "Auto-cohérence : 3 réponses, vote majoritaire"],
  ["Démo Streamlit", "Interface BankCascade dédiée, même charte que cette présentation"],
];
slides.push({
  layout: "BC_CONTENT", title: "Perspectives : chaque limite devient une piste",
  notes: "[B · 0:40] Chaque limite ouvre une piste : des messages tunisiens — derja, arabizi, français — traduits avant la cascade ; de vrais conseillers ; des seuils plus stricts pour les intentions sensibles comme une carte volée ; un vote à trois réponses pour le LLM ; et une interface BankCascade dédiée.",
  els: [
    ...kicker("07", "Conclusion et perspectives", "B"), ...miniPipeline([]),
    ...PERSP.map(([lim, next], i) => card([
      { text: lim, options: { fontSize: 13, color: C.text2 } },
      { text: "   →   ", options: { fontSize: 14, color: C.teal, bold: true } },
      { text: next, options: { fontSize: 15, bold: true } },
    ], { x: M, y: 1.9 + i * 0.86, w: 12.13, h: 0.72, valign: "middle", margin: pad(6, 18), objectName: `!!persp-${i}` }, { enter: "right" })),
  ],
});

// 15 — Références [B]
const REFS = [
  "Casanueva et al. (2020). Efficient Intent Detection with Dual Sentence Encoders. NLP4ConvAI.",
  "Chow (1970). On Optimum Recognition Error and Reject Tradeoff. IEEE Trans. Inf. Theory.",
  "Geifman & El-Yaniv (2017). Selective Classification for Deep Neural Networks. NeurIPS.",
  "Guo et al. (2017). On Calibration of Modern Neural Networks. ICML.",
  "Madras et al. (2018). Predict Responsibly: Learning to Defer. NeurIPS.",
  "Mozannar & Sontag (2020). Consistent Estimators for Learning to Defer to an Expert. ICML.",
  "Chen, Zaharia & Zou (2023). FrugalGPT. arXiv:2305.05176.",
  "Ong et al. (2024). RouteLLM: Learning to Route LLMs with Preference Data. arXiv:2406.18665.",
  "Settles (2009). Active Learning Literature Survey. Univ. of Wisconsin–Madison.",
  "Gilardi et al. (2023). ChatGPT Outperforms Crowd Workers for Text-Annotation Tasks. PNAS.",
  "Sanh et al. (2019). DistilBERT. arXiv:1910.01108 · Qwen Team (2024). Qwen2.5 Technical Report.",
];
slides.push({
  layout: "BC_CONTENT", title: "Références",
  notes: "[B · 0:20] Les références principales ; la liste complète est dans le rapport.",
  els: [
    ...kicker("08", "Références", "B"), ...miniPipeline([]),
    text(REFS.map((r, i) => ({ text: r, options: { breakLine: i < REFS.length - 1, paraSpaceAfter: 6 } })),
      { x: M, y: 1.9, w: 12.13, h: 4.6, fontSize: 14, color: C.text, objectName: "!!refs" }, { enter: "right" }),
  ],
});

// 16 — Merci [B]
slides.push({
  layout: "BC_DARK", notes: "[B · 0:10] Merci de votre attention. Nous pouvons faire une démonstration et répondre à vos questions.",
  els: [
    ...logoMark(M, 0.62, 1.4).map((o) => shape(pres.ShapeType.roundRect, { ...o.rect, line: { type: "none" } })),
    text([{ text: "Bank", options: { color: "FFFFFF" } }, { text: "Cascade", options: { color: C.teal, bold: true } }], { x: M + 0.75, y: 0.58, w: 4, h: 0.5, fontSize: 22, valign: "middle", objectName: "!!brand" }),
    text("Merci !", { x: M, y: 2.5, w: 8, h: 1.2, fontSize: 60, bold: true, color: "FFFFFF", objectName: "!!hero" }),
    text("Questions et démonstration", { x: M, y: 3.75, w: 8, h: 0.6, fontSize: 22, color: "CBD3DE" }),
    ...ROUTES.flatMap((r, i) => {
      const x = 9.35 + i * 1.15, y = 2.65 + i * 0.75, sz = 0.9;
      return [
        shape(pres.ShapeType.roundRect, { x, y, w: sz, h: sz, rectRadius: 0.22, fill: { color: r.color }, line: { type: "none" }, objectName: `!!node-${r.key}` }),
        image(icon(r.icon, "FFFFFF"), { x: x + 0.22, y: y + 0.22, w: sz - 0.44, h: sz - 0.44, objectName: `!!icon-${r.key}` }),
      ];
    }),
  ],
});

// =====================================================================================
// RENDER (+ Morph ghosts)
// =====================================================================================
if (process.env.ONLY) { const keep = process.env.ONLY.split(",").map(Number); for (let i = slides.length; i >= 1; i--) if (!keep.includes(i)) slides.splice(i - 1, 1); }
const objs = slides.map((sd) => {
  const s = pres.addSlide({ masterName: sd.layout });
  if (sd.title) s.addText(sd.title, { placeholder: "title" });
  if (sd.notes) s.addNotes(sd.notes);
  return s;
});
slides.forEach((sd, i) => {
  sd.els.forEach((e) => {
    e.draw(objs[i]);
    // "right" = both ghosts; "in" = only waits off the right edge; "out" = only leaves to the left
    // (progressive builds: an object already on the neighbouring slide must not get a same-name ghost)
    if ((e.enter === "right" || e.enter === "in") && i > 0) e.draw(objs[i - 1], W, 0);
    if ((e.enter === "right" || e.enter === "out") && i < slides.length - 1) e.draw(objs[i + 1], -W, 0);
  });
});

pres.writeFile({ fileName: path.join(__dirname, process.env.OUT || "BankCascade.pptx") }).then((f) => console.log("wrote", f));
