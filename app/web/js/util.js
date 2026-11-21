// Formatting (French), DOM helpers and tiny SVG charts (design book §2.4: one teal series, rest grey).
const NB = " "; // narrow no-break space before % (French typography)

export const pct = (v, d = 1) => (v == null || Number.isNaN(v) ? "—" : `${(v * 100).toFixed(d).replace(".", ",")}${NB}%`);
export const num = (v, d = 0) => (v == null ? "—" : Number(v).toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: d }));
export const ms = (v) => (v == null ? "—" : v >= 1000 ? `${num(v / 1000, 1)}${NB}s` : `${num(v)}${NB}ms`);
export const usd = (v) => (v == null ? "—" : `${num(v, 3)}${NB}$`);

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "html") el.innerHTML = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c != null) el.append(c.nodeType ? c : document.createTextNode(String(c)));
  return el;
}

const SVGNS = "http://www.w3.org/2000/svg";
export function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v != null) el.setAttribute(k, v);
  for (const c of children.flat()) if (c != null) el.append(c.nodeType ? c : document.createTextNode(String(c)));
  return el;
}

export const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** Horizontal bar chart. rows: [{label, value, highlight, note}] ; value in [0,1]. */
export function barChart({ rows, min = 0, max = 1, fmt = pct, width = 640, rowH = 34, labelW = 250, title }) {
  const top = title ? 34 : 6;
  const H = top + rows.length * rowH + 22;
  const x = (v) => labelW + ((v - min) / (max - min)) * (width - labelW - 70);
  const svg = s("svg", { viewBox: `0 0 ${width} ${H}`, role: "img", "aria-label": title || "graphique" });
  if (title) svg.append(s("text", { x: 0, y: 20, class: "title" }, title));
  const g = s("g", { class: "grid" });
  for (let i = 0; i <= 4; i++) {
    const v = min + ((max - min) * i) / 4;
    g.append(s("line", { x1: x(v), x2: x(v), y1: top - 4, y2: H - 18 }));
    g.append(s("text", { x: x(v), y: H - 4, "text-anchor": "middle" }, fmt(v, 0)));
  }
  svg.append(g);
  rows.forEach((r, i) => {
    const y = top + i * rowH;
    svg.append(s("text", { x: labelW - 10, y: y + rowH / 2 + 4, "text-anchor": "end", class: r.highlight ? "val" : null }, r.label));
    const color = r.color || (r.highlight ? css("--accent") : css("--slate-300"));
    const w = Math.max(2, x(Math.max(min, r.value)) - labelW);
    svg.append(s("rect", { x: labelW, y: y + 7, width: w, height: rowH - 14, rx: 4, fill: color }));
    svg.append(s("text", { x: labelW + w + 8, y: y + rowH / 2 + 4, class: "val" }, fmt(r.value) + (r.note ? `  ${r.note}` : "")));
  });
  return svg;
}

/** Line chart. series: [{name, points:[[x,y]], color, width, dash}] ; marks: [{x,y,label,color}] */
export function lineChart({ series, marks = [], xr, yr, width = 640, height = 300, xfmt = pct, yfmt = pct, xlabel, ylabel, title }) {
  const L = 58, R = 18, T = title ? 40 : 14, B = 44;
  const x = (v) => L + ((v - xr[0]) / (xr[1] - xr[0])) * (width - L - R);
  const y = (v) => height - B - ((v - yr[0]) / (yr[1] - yr[0])) * (height - T - B);
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": title || "graphique" });
  if (title) svg.append(s("text", { x: 0, y: 22, class: "title" }, title));
  const g = s("g", { class: "grid" });
  for (let i = 0; i <= 4; i++) {
    const vy = yr[0] + ((yr[1] - yr[0]) * i) / 4, vx = xr[0] + ((xr[1] - xr[0]) * i) / 4;
    g.append(s("line", { x1: L, x2: width - R, y1: y(vy), y2: y(vy) }));
    g.append(s("text", { x: L - 8, y: y(vy) + 4, "text-anchor": "end" }, yfmt(vy, 0)));
    g.append(s("text", { x: x(vx), y: height - B + 18, "text-anchor": "middle" }, xfmt(vx, 0)));
  }
  svg.append(g);
  if (xlabel) svg.append(s("text", { x: (L + width - R) / 2, y: height - 6, "text-anchor": "middle" }, xlabel));
  if (ylabel) svg.append(s("text", { x: 14, y: (T + height - B) / 2, transform: `rotate(-90 14 ${(T + height - B) / 2})`, "text-anchor": "middle" }, ylabel));
  for (const se of series) {
    const d = se.points.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
    svg.append(s("path", { d, fill: "none", stroke: se.color, "stroke-width": se.width || 2, "stroke-dasharray": se.dash || null }));
    if (se.name) {
      const last = se.points[se.points.length - 1];
      svg.append(s("text", { x: x(last[0]) - 4, y: y(last[1]) - 8, "text-anchor": "end", fill: se.color, style: `fill:${se.color};font-weight:600` }, se.name));
    }
  }
  for (const m of marks) {
    svg.append(s("circle", { cx: x(m.x), cy: y(m.y), r: 6, fill: m.color, stroke: "#fff", "stroke-width": 2 }));
    if (m.label) svg.append(s("text", { x: x(m.x) + 10, y: y(m.y) + 4, class: "val" }, m.label));
  }
  return svg;
}

export function metricTile(label, value, delta, good) {
  return h("div", { class: "card metric" }, h("span", { class: "caption" }, label), h("span", { class: "value" }, value),
    delta ? h("span", { class: `delta${good ? " good" : ""}` }, delta) : null);
}

export const ROUTE_FR = { s1: "Modèle rapide (S1)", llm: "LLM (S2)", human: "Revue humaine" };
export const routeBadge = (route, size = "") => h("span", { class: `badge ${route} ${size}` }, ROUTE_FR[route] || route);
export const sleep = (t) => new Promise((r) => setTimeout(r, matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : t));
