// "Méthode": the protocol in one page — splits, rules, hypotheses and where each one stands.
import { h, pct, css } from "./util.js";

export function renderMethod(root, state) {
  const R = state.results;
  const by = R ? Object.fromEntries(R.systems.map((r) => [r.system.split(" ")[0] + (r.system.includes("[B subsample]") ? "#sub" : ""), r])) : {};
  const a = by["A'"], e = by["E"], c = by["C"], d = by["D"], f = by["E''"];
  const verdict = (ok, txt) => h("span", { class: `badge sm ${ok === true ? "ok" : ok === false ? "human" : "llm"}` }, txt);
  const splits = [["Train", 6001, "--route-s1"], ["Calibration", 1500, "--accent"], ["Flux (4 lots)", 2502, "--route-llm"], ["Test officiel", 3080, "--slate-500"]];
  const total = splits.reduce((s, x) => s + x[1], 0);

  root.append(
    h("div", { class: "page-head" }, h("h1", {}, "Méthode"),
      h("p", {}, "BANKING77 : 13 083 messages clients, 77 intentions. Un modèle rapide décide quand il est sûr ; un LLM l'aide quand il hésite ; un conseiller tranche quand personne n'est assez sûr.")),
    h("div", { class: "card" }, h("h3", {}, "Découpage des données (graine 42, stratifié)"),
      h("div", { class: "routebar", style: "height:36px" }, splits.map(([l, n, v]) => h("div", { style: `flex-basis:${(n / total) * 100}%;background:${css(v)}` }, `${l} · ${n.toLocaleString("fr-FR")}`))),
      h("p", { class: "muted", style: "font:var(--text-small);margin-top:var(--space-3)" },
        "Calibration : seuil τ, température, règle de confiance et choix des modèles. Test : uniquement pour mesurer, jamais pour régler. Aucun identifiant de Calibration ou de Test n'entre dans l'entraînement.")),
    h("div", { class: "grid grid-3", style: "margin-top:var(--space-6)" },
      h("div", { class: "card" }, h("h3", {}, "1 · Modèle rapide"), h("p", { class: "muted" }, "DistilBERT affiné (8 époques). Sa confiance est calibrée par mise à l'échelle de température, puis comparée au seuil τ choisi pour escalader 25 % des messages.")),
      h("div", { class: "card" }, h("h3", {}, "2 · LLM"), h("p", { class: "muted" }, "Le LLM reçoit le message et les 5 intentions les plus probables du modèle rapide (ordre mélangé). Sa réponse JSON est validée par un schéma ; une seule relance si elle est invalide.")),
      h("div", { class: "card" }, h("h3", {}, "3 · Règle de confiance"), h("p", { class: "muted" }, "Auto-confiance (le LLM se dit sûr), accord (il confirme le modèle rapide) ou fusion (les probabilités du modèle rapide arbitrent). Sinon : revue humaine, jamais comptée comme correcte."))),
    h("div", { class: "card", style: "margin-top:var(--space-6)" }, h("h3", {}, "Hypothèses et état"),
      h("table", { class: "cmp" }, h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Hypothèse"), h("th", {}, "Constat"), h("th", {}, "État"))),
        h("tbody", {},
          h("tr", {}, h("td", {}, "H1"), h("td", {}, "La cascade est au moins aussi précise que le modèle rapide seul, avec ≤ 30 % escaladés."),
            h("td", {}, a && e ? `Auto-confiance ${pct(e.accuracy_deferred_wrong)} vs ${pct(a.accuracy_deferred_wrong)}${f ? ` ; fusion ${pct(f.accuracy_deferred_wrong)}` : ""}` : "—"),
            h("td", {}, f ? verdict(f.accuracy_deferred_wrong >= a.accuracy_deferred_wrong, f.accuracy_deferred_wrong >= a.accuracy_deferred_wrong ? "tenue (fusion)" : "non tenue") : verdict(false, "non tenue"))),
          h("tr", {}, h("td", {}, "H2"), h("td", {}, "Escalader selon la confiance bat l'escalade aléatoire."),
            h("td", {}, e && c ? `${pct(e.accuracy_decided)} vs ${pct(c.accuracy_decided)} (aléatoire)` : "—"), h("td", {}, verdict(e && c ? e.accuracy_decided > c.accuracy_decided : null, "tenue"))),
          h("tr", {}, h("td", {}, "H3"), h("td", {}, "La calibration réduit l'erreur de calibration (ECE)."),
            h("td", {}, R && R.ece_test ? `ECE test ${pct(R.ece_test[0], 1)} → ${pct(R.ece_test[1], 1)} ; D ≈ E` : "—"), h("td", {}, verdict(false, "sans effet ici"))),
          h("tr", {}, h("td", {}, "H4"), h("td", {}, "Les rounds d'apprentissage augmentent la couverture du modèle rapide."), h("td", {}, R && R.rounds ? "voir Résultats" : "en cours"), h("td", {}, verdict(null, R && R.rounds ? "voir" : "en cours"))),
          h("tr", {}, h("td", {}, "H5"), h("td", {}, "Les étiquettes du LLM valent presque les vraies étiquettes."), h("td", {}, "expérience G non lancée"), h("td", {}, verdict(null, "hors périmètre")))))));
}
