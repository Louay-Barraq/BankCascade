# BankCascade — Design Book v1.1

One visual language for two surfaces: the **PowerPoint presentation** (French, 10 min, Morph transitions) and the **future BankCascade web app** that will replace the Streamlit demo. If the two ever disagree, this book wins; change the book first, then both surfaces.

| | |
|---|---|
| Source of truth | [`design/tokens.json`](tokens.json) → [`tokens.css`](tokens.css) (app) and the PowerPoint theme (§9) |
| Visual specimen | [`design/preview.html`](preview.html) — open it in a browser to see every token and component |
| Owner | _[name]_ — every change goes through a pull request touching `tokens.json` and this file together |
| Decisions | D-010 in `docs/DECISIONS.md` |

---

## 1. Brand foundations

**Name.** BankCascade — always one word, capital B and C. In running text: « BankCascade ». Never "Bank Cascade", "BANKCASCADE" or "BC".

**Idea.** A message falls through three steps until someone is sure enough to answer: a fast model, then an LLM, then a human. The brand says: *fast when it can be, careful when it must be, honest when it isn't sure.*

**Personality.** Calm · precise · transparent. Not playful, not futuristic. A bank's back office that explains itself.

**Logo.** Three rounded bars stepping down to the right (the cascade), in three teal shades, followed by the wordmark *Bank* (navy, medium) *Cascade* (teal-700, bold).

- Files: [`logo.svg`](logo.svg) (horizontal), [`logo-mark.svg`](logo-mark.svg) (mark alone, for favicon / slide corner).
- Clear space: the height of one bar on every side. Minimum size: mark 16 px, horizontal logo 120 px wide.
- On dark backgrounds (navy-900): the wordmark becomes white / teal-500; the bars keep their colours.
- The mark uses **brand teal only**. Never recolour the bars in route colours — blue/amber/red mean *routes* (§2.3), not brand.

## 2. Colour

### 2.1 Palette

| Role | Token | Hex | Use |
|---|---|---|---|
| Canvas | `bg-canvas` | `#F7F8FA` | App background, slide background |
| Surface | `bg-surface` | `#FFFFFF` | Cards, panels, table rows |
| Subtle | `bg-subtle` | `#EEF1F5` | Hover rows, code blocks, inactive chips |
| Border | `border-default` / `border-strong` | `#E2E7EE` / `#CBD3DE` | Card outlines, dividers / inputs |
| Text | `text-primary` | `#0F1B2D` | Headings and body |
| Text 2 | `text-secondary` | `#475569` | Descriptions, table secondary text |
| Muted | `text-muted` | `#64748B` | Captions ≥ 14 px only |
| Accent | `accent` | `#0F9D8A` | Brand teal: highlights, "our system" in charts, icons |
| Accent strong | `accent-strong` | `#0B7D6E` | Teal **text**, primary buttons, links on teal tint |
| Accent tint | `accent-tint` | `#E7F6F3` | Highlight backgrounds, selected states |

### 2.2 Accessibility rules (measured, WCAG 2.1)

- Body text is navy (17.3:1) or slate-600 (7.1:1). Muted slate-500 is 4.5:1 on canvas — captions only.
- **Teal-500 (3.4:1) and amber-600 (3.2:1) are not text colours.** Use them for fills, icons, chart marks and text ≥ 24 px bold. For text, use teal-700 (5.0:1) and amber-700 (5.0:1).
- Primary buttons are teal-700 with white labels (5.0:1), not teal-500.
- Never encode meaning by colour alone: every route also has an icon and a label (§2.3).

### 2.3 Route colours — the system's core semantic

The three paths a message can take are the heart of the product and of the presentation. Their colours are reserved for them everywhere: badges, diagrams, charts, slide accents.

| Route | French label | Fill | Text | Tint | Icon (Lucide) |
|---|---|---|---|---|---|
| System 1 — fast model | **Modèle rapide (S1)** | `#2563EB` blue-600 | `#1D4ED8` | `#EAF1FE` | `zap` |
| System 2 — LLM | **LLM (S2)** | `#D97706` amber-600 | `#B45309` | `#FDF3E4` | `sparkles` |
| Human review | **Revue humaine** | `#DC2626` red-600 | `#B91C1C` | `#FDECEC` | `user-round` |

Red for "human" means *needs attention*, not *error*: phrase it neutrally (§8).

### 2.4 Data visualisation

| Series | Colour |
|---|---|
| S1 / LLM / human shares | the route fills above |
| **Our system** (calibrated cascade, E/F) | teal-500 `#0F9D8A` |
| Baselines | slate-300 `#CBD3DE`; the one baseline you discuss: slate-500 `#64748B` |
| Gridlines | slate-200, 1 px; no chart borders |

Rules: one highlighted series per chart (teal), everything else grey; label lines directly instead of legends when ≤ 4 series; y-axes for accuracy start where the data starts and **say so** in the axis label (e.g. "Précision (axe à partir de 80 %)"); always show units (%, ms, $ / 1 000 messages).

## 3. Typography

**Inter** for everything; **JetBrains Mono** for intent labels (`card_arrival`), code and τ values in tables. Fallbacks: Segoe UI / Aptos (Windows PowerPoint), system-ui.

> Before the presentation, **install Inter on the presenting laptop** (free, Google Fonts / rsms.me/inter) or embed fonts (PowerPoint → Options → Save → *Embed fonts*, Windows only). Without it PowerPoint substitutes and Morph can jump when text widths change.

| App style | Size / line | Weight | Slide style | Size | Weight |
|---|---|---|---|---|---|
| display | 40 / 48 px | 700, −0.02em | title | 40 pt | 700 |
| h1 | 32 / 40 | 700 | section number | 96 pt | 700, teal |
| h2 | 24 / 32 | 600 | heading | 28 pt | 700 |
| h3 | 18 / 26 | 600 | body | 20 pt | 400 |
| body | 16 / 24 | 400 | big metric | 54 pt | 700, tabular |
| small | 14 / 20 | 400 | label | 14 pt | 600 |
| caption | 12 / 16 | 500, +0.02em | footnote / source | 12 pt | 400 |
| metric | 36 / 40 | 700, tabular-nums | | | |

Slides: **nothing below 14 pt** except sources (12 pt). Max 6 lines of body text per slide, max ~12 words per line. Numbers use tabular figures and French formatting: `89,4 %`, `19,8 ms`, `1 500` (narrow no-break space before % and as thousands separator).

## 4. Space, shape, elevation

- **Spacing** on a 4 px base: 4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80. Component padding 16–24 px; section gaps 48–64 px.
- **Radius**: 6 px (inputs, chips), 12 px (cards, buttons), 20 px (hero panels), pill (badges).
- **Elevation**: cards sit on canvas with `shadow-sm` + 1 px border; only overlays (dialogs, popovers) use `shadow-lg`. On slides, use the border, not shadows (shadows look muddy on projectors).
- **Grid**: app 12 columns, 24 px gutter, max 1 200 px. Slides 16:9 (13.333 × 7.5 in), 0.6 in margins, 12 columns.

## 5. Iconography and imagery

- **Lucide** icons, outline, 1.75 px stroke, sized 16/20/24 px (app) or 0.4–0.6 in (slides), coloured by meaning (route colour) or slate-600.
- No stock photos of people or money. Imagery is **the system itself**: the cascade diagram, real messages from BANKING77 in message bubbles, charts from `results/`.
- Customer messages are shown in a "message bubble": surface card, 12 px radius, slate-600 italic quote marks, original English text with the French translation in small text below when needed on slides.

## 6. Motion

| Token | Duration | Use |
|---|---|---|
| fast | 150 ms | hover, press |
| base | 250 ms | panels, badges appearing |
| slow | 400 ms | route reveal in the app (message travels to its decider) |
| morph | 0.7 s | PowerPoint Morph transition default |

Easing: standard `cubic-bezier(0.2, 0, 0, 1)`; elements enter with `enter`, leave with `exit`. Respect `prefers-reduced-motion` in the app (durations → 0).

### 6.1 PowerPoint Morph rules

Morph is the presentation's signature; used with discipline it *explains* the cascade.

1. **Name what persists.** Objects that should travel between slides get the same name prefixed with `!!` in the Selection Pane (e.g. `!!pipeline-s1`, `!!message`, `!!logo`). PowerPoint then morphs them even if their text changes.
2. **Enter from outside, leave to outside.** New content starts just off-slide on the previous slide (place it beyond the right edge, or below), so Morph slides it in; finished content is moved off-slide on the next slide so it slides out. Direction carries meaning: **left → right is the message's journey** (S1 → LLM → human); content you are done with exits left.
3. **One idea per Morph.** At most 3 objects moving at once; the audience must know where to look.
4. **Duration 0.7 s** (up to 1.0 s for the big pipeline reveals); Morph option *Objects* (default), *Words* only for title-to-title morphs.
5. **The persistent pipeline.** A small version of the 3-node pipeline (S1 · LLM · Humain) lives in the top-right corner of every content slide, with the node relevant to the current slide highlighted. It morphs from the large diagram in part 1, so the audience always knows where they are in the story.
6. **No other transitions or animations** (no Fade, Push, fly-ins). Morph, and nothing else.

## 7. Components

Each component is specified once and appears in both the app and the slides. App implementation uses the semantic CSS tokens; slides reuse the same geometry.

**RouteBadge** — pill, 6×12 px padding (app) · icon + French label · tint background, route text colour, 1 px border in route fill at 30 % opacity. Variants: S1, LLM, Humain. Sizes: sm (12 px text), md (14 px).

**ConfidenceMeter** — horizontal track (slate-200, 8 px, pill) filled to the calibrated confidence in the route colour of the outcome; a 2 px navy tick marks τ with the label `τ = 93,6 %` above it. Value shown right-aligned in metric style. The fill is S1 blue when confidence ≥ τ, amber otherwise.

**DecisionCard** — the app's main result: surface card (12 px radius, border, shadow-sm). Top: predicted intent in h2 (mono for the raw label beneath it in caption), RouteBadge on the right. Middle: ConfidenceMeter. Bottom: two columns — S1 top-5 candidates (CandidateList) and the LLM panel (answer, trusted yes/no, one-sentence rationale in italic, latency). Deferred state: intent replaced by « Transmis à un conseiller » with the reason.

**CandidateList** — five rows: intent label (mono, 14 px) + probability bar (route blue at 60 % for non-top rows, full for top) + value. The LLM's choice gets a teal left border and « choix du LLM ».

**PipelineDiagram** — signature visual. Three nodes left to right (circle 56 px or rounded square, route fill, white icon), connected by 2 px slate-300 arrows labelled with the condition (`conf ≥ τ`, `confiance faible`, `non fiable`). Above each node, its name; below, its share of traffic once results exist (e.g. « 75 % »). Large variant for slides 1/3/6; mini variant (nodes 16 px, no labels) for the slide corner and the app header.

**MetricTile** — caption label (uppercase, slate-600, +0.02em) · big number (metric style) · optional delta chip (teal tint for improvement, slate tint for neutral; never red unless it is a real regression). Use for accuracy, coverage, cost, latency.

**ComparisonTable** — header row slate-100, 14 px semibold; rows 48 px; numbers right-aligned tabular; our system's row highlighted with a teal-50 tint and teal-700 bold label (no edge bar); ✓ / ✗ / ~ glyphs in teal-700 / slate-500 / amber-700 for pros/cons tables.

**Button** — primary: teal-700 fill, white 14–16 px semibold, 12 px radius, 40 px tall; hover teal-800; focus 2 px blue-600 ring with 2 px offset. Secondary: white with border-strong, navy text. Destructive actions do not exist in this product.

**MessageInput** — textarea, border-strong, 12 px radius, 16 px text, placeholder « Ex. : ma carte n'est toujours pas arrivée » (slate-500); example chips below it (slate-100 pills).

**Callout** — tinted panel (accent tint, or route tint), no border and no edge bar; a small teal-700 bold label ("Constat", "Problématique") opens it. Edge stripes and single-side borders read as generated filler — set a block apart with tint, never a bar. Used for "key takeaway" boxes on slides and warnings in the app.

## 8. Voice and French microcopy

Tone: clear, sober, *vouvoiement*. Explain why the system did something; never pretend to certainty.

| Situation | Write | Avoid |
|---|---|---|
| S1 decided | « Décidé par le modèle rapide — confiance 97 % » | « Résultat certain » |
| LLM decided | « Le modèle rapide hésitait ; le LLM a choisi parmi ses 5 propositions. » | « L'IA a trouvé la bonne réponse » |
| Deferred | « Transmis à un conseiller : le LLM n'était pas assez sûr. » | « Erreur », « Échec » |
| Invalid LLM output | « Réponse du LLM invalide — transmis à un conseiller. » | « Bug » |
| Disclaimer | « Prototype de recherche — ne prend aucune décision bancaire réelle. » | — |

Glossary (always the same words): *modèle rapide (S1)*, *LLM (S2)*, *revue humaine / conseiller*, *intention* (intent), *seuil τ*, *confiance calibrée*, *taux d'escalade*, *couverture*, *apprentissage actif assisté par LLM* (never « distillation »). Intent labels stay in English mono (`card_arrival`) with a French gloss where helpful.

## 9. Applying the book

### 9.1 Web app (future)

- Import `tokens.css`; components reference **semantic** variables only (`--route-llm`, never `--amber-600`).
- Screens: **Classifier** (MessageInput → DecisionCard, PipelineDiagram in the header lighting up the path taken), **Résultats** (MetricTiles, ComparisonTable, charts restyled with §2.4), later **File de revue** (the human queue).
- The route reveal: after « Classer », the mini pipeline animates the message dot from S1 to the deciding node (slow, 400 ms per hop), then the DecisionCard fades up.

### 9.2 PowerPoint

- **Theme colours** (Design → Variants → Colours → Customise): Dark 1 `0F1B2D`, Light 1 `FFFFFF`, Dark 2 `334155`, Light 2 `F7F8FA`, Accent 1 `0F9D8A`, Accent 2 `2563EB`, Accent 3 `D97706`, Accent 4 `DC2626`, Accent 5 `64748B`, Accent 6 `0B7D6E`, Hyperlink `1D4ED8`. Fonts: Inter / Inter.
- **Slide background**: canvas `#F7F8FA`. Title slide and section dividers may use navy-900 with white text.
- **Persistent elements**: logo mark bottom-left (0.35 in), mini pipeline top-right, slide number + part name bottom-right in 12 pt slate-500, presenter initial (A/B) as a small chip next to it so rehearsals stay on track.
- **Slide templates**: Title · Section divider (big teal number + part title, e.g. « 04 · État de l'art ») · Statement (one sentence, 40 pt) · Diagram (PipelineDiagram large) · Comparison table · Pros/cons two-column · Chart + takeaway Callout · Big numbers (3 MetricTiles) · Message bubble (real customer message → decision) · References.
- **Charts**: re-export from `results/` with this palette, or rebuild them as native PowerPoint charts so they can morph between rounds.

## 10. Governance

- One owner; changes by pull request that edits `tokens.json`, `tokens.css` and this book together, with a screenshot of `preview.html` before/after.
- Add a token only when a second use appears. Do not add colours: the palette is complete for this product.
- Version: `1.1.0` (1.1: Callout and ComparisonTable use tints instead of a left bar; no token change). Bump minor for additions, major if a token is renamed or removed (and list the migration).
