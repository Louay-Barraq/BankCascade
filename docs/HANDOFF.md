# Handoff — BankCascade, continued on the Windows desktop

Written 2026-11-20 on the Mac for the Claude Code session that continues the project on the
Windows 10 desktop. It is meant to be **self-contained**: the previous session's memory does not
travel, so everything that matters is here. Verify anything before acting on it — files win over
this document if they disagree.

Reading order: this file → `CLAUDE.md` (project rules) → `docs/DECISIONS.md` (D-001 … D-017) →
`docs/TASKS.md` → the doc relevant to your task (`PRD.md`, `TECHNICAL_SPEC.md`, `EXPERIMENTS.md`,
`LLM_PROMPT.md`, `SETUP_WINDOWS.md`, `design/DESIGN_BOOK.md`).

---

## 0. Update — 21 Nov 2026 (desktop session). Read this first; §3, §7, §13–14 below are from 20 Nov.

Done on the desktop (decisions D-013 … D-017 in `docs/DECISIONS.md`):
- **Steps 0–2 of §14 done.** Desktop LLM latency measured (D-013: 3.7 s top-5 / 7.4 s 77-label; 7B runs 84 % GPU).
- **Probe redefined** on the **375** least-confident Calibration items (= the 25 % the cascade escalates), with a cascade-level estimate per trust rule. Prompt **v2** (hand-written descriptions for all 77 intents, 4 examples) lifts the LLM from 0.549 to **0.584**, still below S1's 0.637 there; new `llm.trust_rule: agreement` (D-014).
- **S1 encoder:** RoBERTa-base 0.897 vs DistilBERT 0.894 on Calibration → keep DistilBERT; DeBERTa-v3 diverged (D-015).
- **Fine-tuned System 2** (QLoRA on Kaggle, `docs/FINETUNE_KAGGLE.md`): 3B gained only +1.1 points over zero-shot 3B (D-016). A 7B fine-tune (2 epochs, no packing) is imported as `bankcascade-qwen7b`.
- **Freeze (D-017):** prompt v2 is the default in `config/default.yaml`; `run-static` reports E (self-confidence) and E′ (agreement); B/B′ on a stratified 770 Test subsample.
- **run-static done** → `results/20261120-193220_default_run-static`: A′ 0.913 · E 0.910 · E′ 0.966 (10.1 % to humans) · C 0.893 · B′ 0.834 · B 0.670; D = E (T ≈ 0.99). Summary in `README.md` → Results.
- Tools added: `export-ft-data`, `llm.think` (thinking models), `scripts/run_logged.ps1` + `watch_log.ps1` (background runs with a read-only watcher — a clicked console window pauses a job on Windows), `scripts/probe_candidates.ps1`, `scripts/import_ft_model.ps1`, `scripts/probe.ps1`.

Night of 21 Nov (autonomous run, details in `docs/GOAL.md`, D-018, D-019):
- **System 2 = fine-tuned Qwen2.5-7B** (`bankcascade-qwen7b`, QLoRA on Kaggle; 0.621 on the escalated Calibration set — beat gemma4:e4b 0.589, qwen2.5 zero-shot 0.584, llama3.1:8b 0.555; qwen3.5:9b too slow on 6 GB). GGUF in `artifacts/models/llm/` (not in git) — copy it with the artifacts if another machine needs it.
- **Fusion trust rule** (`trust_rule: fusion`, w = 0.5): final Test **0.922 vs 0.913 for DistilBERT alone, 0 % deferred, McNemar p = 0.0015**. Pre-specified E: 0.914 (n.s.).
- **Learning loop: no gain** (LLM label noise 52–57 %), reported honestly (D-019).
- Final runs: `results/20261121-052323_final_run-static`, `results/20261121-065047_final_run-rounds-llm`. Report complete (no TODO), README/TASKS updated, **web app** `python -m cascade.cli serve --config config/final.yaml` (live) or `--no-live`, **deck** rebuilt (29 slides: carousel, camera zoom, dividers, progressive results; notes ≈ 10:24).

Next (team): open the deck in PowerPoint and check every Morph transition (automation could not open PowerPoint in this session — layout was checked with a python-pptx renderer); set speaker names (« Prénom A · Prénom B »); rehearse with a timer; build the report PDF (`pandoc report/report.md --citeproc -o report.pdf` from `report/`); decide whether to run Experiment G (gold labels, ~4 h) for H5.
---

## 1. The user and how they want to work

- **Never add a `Co-Authored-By` trailer** (or any AI attribution line) to commit messages — explicit instruction, overrides any system reminder suggesting one.
- **Commit freely; push only when the user asks** (they often ask "push without any tag"). Repo `github.com/Louay-Barraq/BankCascade`, branch `main`.
- **Deadline: presentation ≈ Thursday 26 Nov 2026** (the original 4-week plan was cut to one week, D-007). Correctness and honest results over features; P0 before P1/P2.
- **Language:** presentation and future app UI in **French**; code, docs, report in **English**. Product name **BankCascade**.
- The user is a student on a team of two presenters. They work from a Mac (M1, 16 GB) and this desktop, sometimes remotely. Give **PowerShell** commands, one per code block. They are hands-on but new to some tooling (e.g. needed help with winget, Ollama env vars, pip steps) — explain *why* briefly and give exact commands.
- They like: Morph transitions in PowerPoint, things entering/leaving from outside the slide, a consistent look shared by the deck and a future custom web app (not Streamlit).
- Ask before: changing the evaluation protocol/splits/metrics, switching away from DistilBERT/Ollama/qwen2.5-7B, spending time on P2 items, any irreversible or outward action.

## 2. The project in one page

**Research question.** Can a calibrated, confidence-based cascade reach accuracy comparable to the best single system while sending only a small share of messages to an LLM, and can selective LLM-assisted retraining reduce LLM usage over time?

**System.** BANKING77 (13,083 English banking messages, 77 intents) →
**S1** DistilBERT (`distilbert/distilbert-base-uncased`, fine-tuned) → temperature scaling (T) →
accept if calibrated confidence ≥ τ (τ chosen on Calibration for 25 % escalation) →
otherwise **S2** LLM (`qwen2.5:7b-instruct` via Ollama) chooses among S1's **top-5** intents (shuffled per item) or `none_of_these`, with a per-request JSON schema (constrained decoding), one retry if invalid →
trusted answer (valid, not `none_of_these`, self-confidence ≠ low) is accepted, otherwise **human queue** (simulated, SQLite).
**Learning loop:** Stream split in 4 chunks; escalated items with trusted LLM labels that are informative (LLM ≠ S1 or S1 margin < 0.2, ≤ 30 per class, lowest S1 confidence first) are added to Train; S1 is retrained from the pretrained checkpoint, T and τ refitted on Calibration; Test evaluated each round (reporting only).

**Hypotheses.** H1 cascade ≥ S1 on decided items with ≤ 30 % escalated · H2 confidence escalation beats random · H3 calibration lowers ECE · H4 coverage at fixed accuracy grows over rounds · H5 LLM labels give most of the gain of gold labels (Experiment G).

**Systems compared (on Test):** A TF-IDF · A′ DistilBERT · B LLM only, 77 labels · B′ LLM only, S1 top-5 · C random escalation · D raw-confidence cascade · E calibrated cascade · F adaptive (rounds) · G adaptive with gold labels (stretch).

**Splits** (stratified, seed 42, from the official train set): Train 6,001 (of which a 10 % dev slice, 601, for early stopping) · Calibration 1,500 · Stream 2,502 (4 chunks) · Test = official test 3,080. Low-resource variant: Train 1,800.

**Golden rules (CLAUDE.md):** no leakage (`assert_disjoint` before training), nothing tuned on Test, deferred ≠ correct, selection never reads gold unless `loop.label_source=gold`, LLM output always validated, every LLM call cached, config-driven (no magic numbers), say "LLM-assisted active learning" never "distillation".

## 3. What happened so far (chronological)

| When (Nov) | What | Ref |
|---|---|---|
| 19 | Docs reviewed; schedule compressed to one week; P1/P2 descoped | D-007 |
| 19 | Mac env: Python 3.14 venv, Ollama; slow network → parallel wheel download; BANKING77 loaded from `PolyAI/banking77` | D-008 |
| 19 | M0 + most of M1–M3 code written; 50+ tests | commits 397192b… |
| 19 | TF-IDF trained (calib 0.844); DistilBERT 5 epochs (calib 0.885), calibration T=0.78, ECE 0.068→0.017 | — |
| 19–20 | Streamlit demo; shared `build_cascade()` | 0c772a2 |
| 20 | DistilBERT retrained with 8 epochs (calib **0.894**) → model now near-calibrated (T=0.99) | D-009 |
| 20 | Report sections 1–5, 8, 9 drafted (`report/report.md`, `report/references.bib`) | — |
| 20 | **LLM probe: NO-GO** (tie 0.470 vs 0.470), complementary errors | D-011 |
| 20 | Presentation brand/design book; deck generator; deck fixed to open without repair | D-010, a60730f, 1399418 |
| 20 | Desktop speed-ups (parallel LLM calls, Ollama options, LLM unload before retrain, Windows fixes) | D-012 |
| 20 | Desktop set up; Ollama env issues diagnosed; Windows cache race found and fixed | 5042560 |

## 4. Repository map

```text
CLAUDE.md                      project rules (read it)
config/default.yaml            all parameters; config/low_resource.yaml; config/desktop.yaml (speed-only)
docs/                          PRD, TECHNICAL_SPEC, EXPERIMENTS, LLM_PROMPT, TASKS, DECISIONS,
                               REPORT_OUTLINE, SETUP_WINDOWS, HANDOFF (this file)
src/cascade/
  cli.py                       typer CLI: prepare-data, train-s1, calibrate, llm-probe, run-static,
                               run-rounds, plots, predict
  config.py                    pydantic config; partial YAML merged on default.yaml; --set a.b=c
  utils.py                     seeds, run folders (config + git hash), timers, device, UTF-8 console
  data/load.py, splits.py, labels.py     BANKING77 loader (3 fallbacks), splits + leakage checks, label info
  models/tfidf.py, transformer.py, factory.py   S1 models (plain PyTorch loop, cuda/mps/cpu, AMP on CUDA)
  uncertainty/features.py, calibration.py       softmax/margin/entropy/top-k; TemperatureScaler, ECE
  routing/thresholds.py, router.py              τ sweep and pick_tau; Router
  llm/client.py                Ollama + OpenAI-compatible clients (num_ctx, keep_alive, unload())
  llm/schema.py, prompt.py     JSON schema per request; prompts v1 (candidates / full)
  llm/cache.py                 disk cache, per-key lock, Windows-safe atomic write
  llm/system2.py               classify(): cache → call → validate → 1 retry → trust rule
  llm/probe.py                 go/no-go probe + complementarity metrics
  pipeline/cascade.py          Cascade.process() → Decisions (parallel escalation)
  pipeline/calibrate.py        fit T and τ on Calibration; calibration.json next to the model
  pipeline/context.py          load splits/labels/models/logits; build_cascade()
  loop/buffer.py, selection.py, rounds.py       SQLite buffer + human queue; selection; learning loop
  eval/metrics.py, baselines.py, plots.py       metrics (deferred≠correct), run-static, charts 1–6
app/streamlit_app.py           demo (classify + results dashboard); auto-disables LLM if unavailable
tests/                         54 pytest tests (metrics, calibration, thresholds, selection, schema,
                               leakage, cascade, system2 incl. concurrency, plots, config, CLI)
report/report.md, references.bib   the written report (Markdown → pandoc)
design/                        DESIGN_BOOK.md v1.1, tokens.json/.css, logo SVGs, preview.html
presentation/                  build_deck.js (pptxgenjs), postprocess.py (theme + Morph), BankCascade.pptx
results/<run_id>/              one folder per experiment: config.yaml, git_hash.txt, metrics.json, CSVs, plots
data/, artifacts/              NOT in git (splits, models, llm_cache, buffer.sqlite)
```

## 5. Key configuration

`config/default.yaml` (read it for the full list). Values that matter now:
`s1.epochs: 8`, `s1.batch_size: 32`, `s1.amp: true` · `routing.target_escalation_rate: 0.25` ·
`llm.model: qwen2.5:7b-instruct`, `llm.top_k: 5`, `llm.few_shot_examples_per_label: 2`,
`llm.prompt_version: v1`, `llm.temperature: 0.0`, `llm.max_tokens: 150`, **`llm.timeout_s: 30`**,
`llm.concurrency: 1`, `llm.num_ctx: 2048`, `llm.keep_alive: 30m` ·
`loop.min_margin_sel: 0.20`, `loop.per_class_cap: 30` · `eval.run_llm_only: true`,
`eval.llm_only_max_items: null` (full Test — pending team decision).
`config/desktop.yaml` only sets `llm.concurrency: 2` and `s1.eval_batch_size: 512` (results unchanged).
**On the desktop today use `--set llm.concurrency=1`** (Ollama runs with one slot, see §9).

The LLM cache key = model tag + messages + schema + temperature + seed + max_tokens + prompt_version.
Changing the prompt, examples, top-k or model ⇒ new keys ⇒ new LLM calls. Bump `llm.prompt_version`
whenever the prompt text changes.

## 6. Commands (desktop, PowerShell, venv active)

```powershell
cd C:\Users\Ellou\develop\BankCascade
```
```powershell
.\.venv\Scripts\Activate.ps1
```
```powershell
git pull
```
```powershell
pytest -q
```
```powershell
python -m cascade.cli llm-probe --n 200 --config config/desktop.yaml --set llm.concurrency=1
```
```powershell
python -m cascade.cli run-static --config config/desktop.yaml --set llm.concurrency=1
```
```powershell
python -m cascade.cli run-rounds --config config/desktop.yaml --set llm.concurrency=1
```
```powershell
python -m cascade.cli plots --run results\<run_id>
```
```powershell
python -m cascade.cli predict "My card still hasn't arrived" --config config/desktop.yaml
```
```powershell
streamlit run app/streamlit_app.py
```
Deck rebuild:
```powershell
cd presentation; node build_deck.js; ..\.venv\Scripts\python postprocess.py BankCascade.pptx; cd ..
```

## 7. Results so far (Calibration only — Test not evaluated yet)

| What | Value | Folder in `results/` |
|---|---|---|
| TF-IDF | acc 0.844, macro-F1 0.839, top-5 0.975, 0.4 ms/msg | `20261119-233424_default_train-s1-tfidf` |
| DistilBERT 8 ep. | acc **0.894**, macro-F1 0.891, top-5 0.982, 19.8 ms/msg CPU (p95 24.1) | `20261120-004149_default_train-s1-distilbert` |
| Calibration | T 0.99; ECE 0.025 → 0.023; τ 0.936 (τ_raw 0.933); S1 selective acc 0.980 at 25 % escalation | `20261120-005514_default_calibrate` |
| (5-epoch model, superseded) | acc 0.885; T 0.78; ECE 0.068 → 0.017 | `20261119-234622_…`, `20261119-235622_…` |
| **LLM probe** (200 least-confident calib items, max conf 0.79) | S1 **0.470**; LLM top-5 **0.470**; LLM 77 labels 0.370; S1 top-5 recall 0.895; invalid 0 %; `none_of_these` 4.5 %; trusted 95.5 %; acc on trusted 0.492; Mac latency 6.1 s (top-5) / 10.6 s (77) | `20261120-005650_default_llm-probe` |
| Complementarity | both right 49 · S1 only 45 · LLM only 45 · neither 61 · oracle 0.695 · agree 38 % → 64.5 % correct; disagree → each 36 % | same, `metrics.json["complementarity"]` |

Reading: S1 is already 98 % accurate on the 75 % it keeps; the remaining 25 % are genuinely hard
(and partly ambiguous labels). The LLM is not better on average there, but it is right on a
different subset — the trust rule is what fails (the LLM almost always claims high/medium confidence).
S1's 89.4 % (vs ~93 % published) is mostly because it trains on 5,400 messages, not 10,003 (Calibration
and Stream are held out by design) — say so in the report.

## 8. Decisions in force (summary of `docs/DECISIONS.md`)

D-001 BANKING77 · D-002 splits 60/15/25 + official Test · D-003 candidate-restricted prompt (top-5 + none) · D-004 retrain from pretrained each round · D-005 deferred never correct · D-006 terminology · D-007 one-week schedule, descoped self-consistency/router/ablations/multi-seed/dashboard polish, G and low-resource are stretch · D-008 Python ≥ 3.11, auto device, DistilBERT repo id, plain PyTorch loop · D-009 8 epochs (and the calibration side effect) · D-010 French deck/app, BankCascade, calm-fintech look, speaker split · D-011 probe NO-GO + complementarity + options · D-012 desktop speed settings (no result changes).

## 9. Environment details

**Mac (M1, 16 GB, macOS):** `/Users/louay/develop/BankingCascadeSystem`, venv Python 3.14 (torch 2.15, transformers 5.23, datasets 5.2), Ollama 0.40.16 with qwen2.5 7B/3B (+ older `qwen3.5:4b`, `qwen2.5-coder:1.5b`), Inter font installed, PowerPoint (sandboxed: AppleScript PNG export into the project folder is blocked). Slow internet (≈ 200 KB/s per connection to Hugging Face, very slow to PyPI). `bankcascade-artifacts.zip` (259 MB) in the project root = data + models + LLM cache.

**Desktop (Windows 10, GTX 1660 Super 6 GB, driver 621.01 / CUDA 13.5):** `C:\Users\Ellou\develop\BankCascade`; Python 3.12.10 via **Scoop**; venv `.venv`; torch `2.11.0+cu128`, `torch.cuda.is_available()` = True; requirements + `pip install -e .` installed (they were initially missing); artifacts zip restored and verified (cached probe reproduces in seconds). 53/54 tests passed before the cache-race fix (`5042560`) — after `git pull` all 54 should pass.

**Ollama on the desktop — read before any LLM run:**
- `setx` variables did not reach the tray app (inherits Explorer's old environment) — the log showed `OLLAMA_FLASH_ATTENTION:false`, empty `OLLAMA_KV_CACHE_TYPE`. Working method until the user signs out/in: a dedicated PowerShell window with
  `$env:OLLAMA_FLASH_ATTENTION="1"; $env:OLLAMA_KV_CACHE_TYPE="q8_0"; $env:OLLAMA_KEEP_ALIVE="30m"; $env:OLLAMA_NUM_PARALLEL="1"; $env:OLLAMA_CONTEXT_LENGTH="2048"`
  then `ollama serve`, kept open. Confirm in its `server config` line. The last probe attempt failed only because no server was running (`WinError 10061`).
- Measured: without the settings 7B = **1.3 tok/s** (VRAM spilling to RAM); with them **22 tok/s** generation, prompt eval ~44 tok/s on a 30-token prompt, `ollama ps` **16 % CPU / 84 % GPU**, `nvidia-smi` 4.5/6.1 GB used. Only 5.0 GiB was free at server start: Chrome, NVIDIA App + overlay, Claude desktop app hold VRAM. Suggested (status unknown): NVIDIA Control Panel → *CUDA – Sysmem Fallback Policy* → *Prefer No Sysmem Fallback*; disable NVIDIA overlay; close Chrome/Claude during runs; if the CPU has an iGPU, plug the monitor into the motherboard.
- `qwen2.5:3b-instruct` fits fully: **83 tok/s** — but switching model changes results and invalidates the cache (team decision).
- **Timeout risk:** at ~44 tok/s prompt eval a 77-label prompt (~1,200 tokens) needs ~25–30 s, close to `llm.timeout_s: 30`. If you see `ReadTimeout` warnings, add `--set llm.timeout_s=120`.

## 10. Report status (`report/report.md`)

Drafted: 1 Introduction (RQ, H1–H5, contributions), 2 Related work, 3 Dataset (stats + confusable pairs from Calibration), 4 Method (every parameter from the config), 5 Experimental setup (systems, protocol, hardware/software, latency & cost accounting), 8 Discussion & limitations (calibration finding written; result-dependent parts TODO), 9 Conclusion & future work (result sentences TODO). Missing: **6 Results, 7 Error analysis**, Appendix A prompt + example. 19 `TODO` markers (`grep -n TODO report/report.md`). **All 21 references in `references.bib` were entered from memory — verify each.** Build: `pandoc report/report.md --citeproc -o report.pdf` (from `report/`). The professor's required report format is still unknown.

## 11. Presentation and design status

**Professor's imposed plan (French):** 1 Introduction · 2 Problématique · 3 Choix du sujet · 4 État de l'art (the problem → methods that solved it) · 5 Étude comparative (pros/cons of each approach, justify our choice) · 6 Partie expérimentale · 7 Conclusion et perspectives (pros/cons of our solution, perspectives from its limits) · 8 Références. **10 minutes, 2 presenters, alternating every two parts: A = 1–2, B = 3–4, A = 5–6, B = 7–8.**

**Deck** `presentation/BankCascade.pptx`, generated — edit `build_deck.js`/`postprocess.py`, never the .pptx by hand. 16 slides: 1 title · 2 intro (message bubbles, "77 intentions") · 3 problématique (two options + question) · 4 choix du sujet · 5 état de l'art (5 approaches + "notre angle") · 6 comparison table · 7 our solution (pipeline diagram + loop) · 8 protocol (splits bar + 3 rules) · 9 S1 results tiles + calibration finding · 10 probe chart + complementarity takeaway (reads the **latest** `results/*llm-probe*/metrics.json`) · 11 cascade vs baselines (**placeholder**) · 12 learning loop (**placeholder**) · 13 strengths/limits · 14 perspectives · 15 references · 16 merci. Speaker notes in French with timing on every slide. Speaker names still "Prénom A · Prénom B".
Morph conventions: every slide after the first has a 0.7 s Morph transition (injected by `postprocess.py`); objects named `!!…` are matched across slides; the three route nodes `!!node-s1/llm/hum` + `!!icon-*` go big (slide 1) → mini pipeline top-right → big diagram (slide 7) → mini; elements with `enter:"right"` get off-slide copies on the neighbouring slides (slide in from the right, out to the left). **Charts must not get off-slide copies** (that caused a repair prompt). pptxgenjs margins are `[left, right, bottom, top]` — use the `pad()` helper. The deck opens without repair since `a60730f` (cause was an undeclared third `<c:axId>` in the chart, now stripped by `postprocess.py`). Visual QA in PowerPoint was not completed on the Mac (sandbox) — on Windows, PowerPoint COM automation or the PowerPoint add-in can export slides for checking.

**Design book** `design/DESIGN_BOOK.md` v1.1 + `design/tokens.json` (single source) + `tokens.css` + `preview.html`: off-white `#F7F8FA`, navy `#0F1B2D`, teal `#0F9D8A` (text variant `#0B7D6E`), route colours S1 blue `#2563EB`, LLM amber `#D97706` (text `#B45309`), human red `#DC2626`; Inter; French microcopy (« Transmis à un conseiller »); no edge stripes/accent bars. The future web app must use these tokens.

## 12. Known issues and gotchas

- The deck reads the **newest** probe folder: any new probe run (e.g. the latency check) changes slide 10. Keep the reference probe newest, or pin it (add an env/config option in `build_deck.js`) before rebuilding.
- Windows cache race with parallel requests: fixed in `5042560`. If `test_parallel_escalation_matches_sequential` fails with `PermissionError`, pull.
- The earlier probe run's `metrics.json` got its `complementarity` block added afterwards from its own `probe.csv` (noted in the file).
- `train-s1` saves calib/stream/test logits next to the model; later commands reuse them only if item IDs match.
- `run-static` runs B′ first so C/D/E hit the cache; B (77 labels) is the slowest part.
- Cost figures are estimates priced as a cheap hosted model ($0.15 / $0.60 per million tokens).
- `results/**/*.parquet` is git-ignored (predictions); metrics/CSVs/plots are committed.
- Untracked `BankCascade  -  Repaired.pptx` on the Mac (PowerPoint artefact) — ignore.

## 13. Open decisions (need the user / team)

1. **Which NO-GO fix to try** (D-011): (a) prompt v2 · (b) stronger LLM · (c) top-k 3 · (d) agreement-based trust rule — or report the negative result as is.
2. **B/B′ budget:** full Test (~6,000 LLM calls) or a fixed stratified subsample via `eval.llm_only_max_items` (protocol change; if subsampled, also report the cascades on the same subsample).
3. **Where the LLM runs** (desktop 7B with CPU split vs Mac 7B vs desktop 3B) — after the latency measurement.
4. H3 wording (calibration barely helps the 8-epoch model) — reword or report the 5- vs 8-epoch contrast.
5. Report format required by the professor; speaker names for the slides; whether to attempt the Tunisian-messages extension (P2, after P0).

---

## 14. NEXT STEPS (in order)

Each step: what to run, what "done" looks like. Commit after each step (no trailer); push when the user asks.

**Step 0 — Sync and sanity (10 min).**
`git pull`; `pytest -q` → 54 passed. Start Ollama per §9 (dedicated window with env vars + `ollama serve`, or the tray after the user signed out/in). `ollama ps` after a test call; note GPU split.

**Step 1 — Measure desktop LLM latency (≈ 5 min).**
`python -m cascade.cli llm-probe --n 220 --config config/desktop.yaml --set llm.concurrency=1 --set llm.timeout_s=120`.
Compute the mean latency of the **20 new items** from `probe.csv` (rows 201–220: `cand_latency_ms`, `full_latency_ms`); the first 200 carry the Mac's cached latencies. Then **rename that results folder** to `…_llm-probe-latency` (so the deck still reads the reference probe) or delete it. Done = per-call desktop latency for both modes, compared with the Mac (6.1 s / 10.6 s); recommend to the user where the LLM should run; record as a short decision (D-013).

**Step 2 — Decide and test the NO-GO fix (½ day, user decides).**
Present options (a)–(d) with cost; suggested order (a) then (b)/(d). For (a): add `data/label_descriptions.yaml` with one-line definitions at least for the confusable intents (Dataset §3 list: `card_arrival`/`card_delivery_estimate`, `card_not_working`/`declined_card_payment`, `compromised_card`/`lost_or_stolen_card`, `card_payment_fee_charged`/`transfer_fee_charged`, `top_up_failed`/`top_up_reverted`, `card_payment_not_recognised`/`direct_debit_payment_not_recognised`), raise `few_shot_examples_per_label` (e.g. 4), set `llm.prompt_version: v2`, update `docs/LLM_PROMPT.md`. Run `llm-probe --n 200` (candidates mode is what matters; pass `modes` if you add a CLI flag to skip the slow 77-label mode). For (d): implement an `llm.trust_rule: self_confidence | agreement` switch (agreement ⇒ trusted only if LLM label = S1 label), unit-test it, and evaluate it on the existing probe CSV first (no LLM calls needed). Done = a probe result per option on Calibration, a decision recorded (GO/NO-GO for the chosen variant), TASKS/DECISIONS updated, report §6 note.

**Step 3 — Static experiment (evening run).**
Agree the B/B′ budget (open decision 2). Then `run-static --config config/desktop.yaml --set llm.concurrency=1` (+ `--set eval.llm_only_max_items=N` if agreed, + `--set llm.timeout_s=120`). Check `results/<run>/main_table.csv`, charts 1–4, `metrics.json` (ECE on Test, LLM accuracy on escalated, deferral rate, cost saving vs B). Done = main table filled for A, A′, B, B′, C, D, E.

**Step 4 — Learning loop (overnight).**
`run-rounds --config config/desktop.yaml --set llm.concurrency=1 --set llm.timeout_s=120`. It unloads the LLM before each retrain (6 GB). If training reports NaN/inf → `--set s1.amp=false`. Check `rounds.csv`, `stream_chunks.csv`, charts 5–6, LLM label noise of selected cases. Done = rounds 0–4 table and charts. Stretch if time: `run-rounds --label-source gold` (Experiment G) and overlay with `plots --run <F> --compare <G>`; low-resource with `--config config/low_resource.yaml` (needs its own `train-s1` first).

**Step 5 — Fill the report (½ day).**
`report/report.md` §6 (results tables from `main_table.csv`, `rounds.csv`; charts from `results/*/plots/`), §7 error analysis (confused pairs S1 vs cascade; one LLM rescue, one LLM mistake, one deferral from `predictions_test_*.parquet`), resolve every `[TODO]` (grep), finish Appendix A (prompt + one real probe example), verify all references, decide H3 wording. Done = no TODO left; pandoc builds.

**Step 6 — Finish the deck (½ day).**
In `build_deck.js`: replace placeholders on slides 11 (main comparison — a native bar chart or table of accuracy/escalation/deferral/cost for A′, B, C, E) and 12 (routing per round, stacked bars), reading `results/` like slide 10 does; update slide 10/13/14 text to the final story; set real speaker names; check timing (~10 min) in the notes. Rebuild, open in PowerPoint (Windows), check every slide and the Morph flow, embed fonts (File → Options → Save → Embed fonts). Done = deck final, rehearsed once with a timer.

**Step 7 — Demo and README.**
`streamlit run app/streamlit_app.py` with the final model; prepare 3 demo messages (an easy S1 one, an LLM rescue, a deferral). Update `README.md` results section and commands. Tick TASKS.md (T4.1–T4.7).

**Suggested calendar:** Fri 20 steps 0–2 · Sat 21 step 2 decision + step 3 (evening) · Sun 22 step 4 (overnight) · Mon 23 steps 5–6 · Tue 24 step 6 + rehearsal · Wed 25 buffer/polish · Thu 26 presentation.
