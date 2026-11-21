# Task Backlog — banking77-cascade

Status: `[ ]` todo · `[~]` in progress · `[x]` done. Owner: fill in initials. IDs map to PRD requirements.
Rule: finish every P0 task of a milestone before starting P1/P2 tasks.

**Schedule: 1 week (19 → 26 Nov 2026), see D-007.** Milestones are now days, not weeks.
Long LLM runs (Ollama on CPU/M1 is ~2–10 s per call) must be started **overnight**, so the
code that launches them has to be ready by the evening of the day listed.
Tasks marked **(stretch)** are only done if every P0 task is finished; **(cut)** = future work in the report.

## Milestone 0 — Repo setup (day 1, Thu 19 Nov)
- [x] T0.1 Create repo skeleton per `TECHNICAL_SPEC.md` §3, `git init`, `.gitignore`, `pyproject.toml`, ruff, pytest. **Done when** `pytest` runs (0 tests OK).
- [x] T0.2 `config.py`: pydantic settings loading `config/default.yaml` with CLI overrides.
- [x] T0.3 `utils.py`: `set_seed`, `new_run_id`, run-folder creation (config + git hash), timer, logger.
- [x] T0.4 Typer CLI skeleton with all commands from spec §11 (stubs).
- [x] T0.5 Install Ollama + pull `qwen2.5:7b-instruct` and `qwen2.5:3b-instruct`; time one call of each. — Ollama + qwen2.5 7B/3B on Mac (warm 7B call ~6–7 s) and desktop (see docs/HANDOFF.md)

## Milestone 1 — Data, System 1, feasibility (days 1–2, Thu 19 – Fri 20 Nov)
- [x] T1.1 (FR-D1) `load_banking77()` with 3 fallbacks; asserts on sizes. Owner: __
- [x] T1.2 (FR-D2..D5) `make_splits()`, save parquet, class-distribution log, `assert_disjoint`; `test_splits_no_leakage`. Owner: __
- [x] T1.3 `labels.py`: id2label, readable descriptions, 2 train examples per label. Owner: __
- [x] T1.4 (FR-S1) TF-IDF + LR model; accuracy, macro-F1 on calib. Owner: __ — calib acc 0.844, macro-F1 0.839, top-5 0.975
- [x] T1.5 (FR-S2) DistilBERT fine-tuning (local MPS or Colab/Kaggle notebook calling `src/` code; core logic stays in `src/`). Save to `artifacts/models/`. Owner: __ — 8 epochs (D-009) on M1/MPS in 12.6 min; calib acc 0.894, macro-F1 0.891, top-5 0.982 (5 epochs: 0.885)
- [x] T1.6 (FR-S3, S4) Inference latency on CPU; top-1/top-5 accuracy. Owner: __ — DistilBERT 19.8 ms mean / 24.1 ms p95 on CPU; TF-IDF 0.4 ms
- [x] T1.7 (FR-L1, L3, L5) Ollama client + JSON schema + cache; `test_schema`. Owner: __ — done; live via llm-probe: 0 % invalid output over 400 calls
- [x] T1.8 (FR-L2) Prompt builder (candidate-restricted + full-label) per `LLM_PROMPT.md`. Owner: __ — done; live via llm-probe (prompt v1)
- [x] T1.9 `llm-probe` command (EXPERIMENTS §2). **Go/no-go decision recorded in DECISIONS.md by end of day 2.** Owner: __ — done: NO-GO as specified, complementary errors — D-011

## Milestone 2 — Static calibrated cascade (days 3–4, Sat 21 – Sun 22 Nov)
- [x] T2.1 (FR-U1) `features.py` + `test_features`.
- [x] T2.2 (FR-U2) `TemperatureScaler`, `ece()`, reliability bins + `test_calibration`. — 8-epoch model: T=0.99, ECE (calib) 0.025 → 0.023 (already near-calibrated, see D-009); τ=0.936 at 25 % escalation, S1 selective acc 0.980
- [x] T2.3 (FR-R1..R3) `thresholds.py` sweep + pick_tau; `router.py`; `test_thresholds`.
- [x] T2.4 (FR-L3, L6) `system2.py`: validation, retry, trust rule, latency/cost logging. — done; live via llm-probe; trust rule passes 95.5 % (weak filter, D-011)
- [x] T2.5 (FR-H1, H2) Human queue in SQLite; deferral handling in metrics.
- [x] T2.6 `pipeline/cascade.py`: `Cascade.process()` returning `Decision`s. — implemented, tested, used by `run-static`
- [~] T2.7 (FR-E1) Baselines A, A', B, B', C, D, E in `baselines.py`; `run-static` command. **Start the LLM-only baseline (B) run on the evening of day 3** — it is the longest run. — done: run `20261120-193220_default_run-static` (frozen setup D-017; B/B′ on a stratified 770 subsample; E′ = agreement trust rule). A′ 0.913 · E 0.910 (1.1 % deferred) · E′ 0.966 (10.1 % deferred) · C 0.893 · B′ 0.834 · B 0.670
- [x] T2.8 (FR-E2, E3) `metrics.py` (all metrics in EXPERIMENTS §4) + charts 1–4. — charts 1–4 generated in the run-static folder
- [x] T2.9 `predict` CLI command for single messages (needed by the demo). — done; ran live (S1 path and LLM path)

- [x] T2.10 NO-GO follow-up (D-011 options): escalated-set probe with cascade estimate per trust rule, prompt v2 (hand-written descriptions, 4 examples), `llm.trust_rule: agreement` — D-014.
- [x] T2.11 Model upgrades on Calibration only: RoBERTa/DeBERTa S1 (D-015, keep DistilBERT); QLoRA fine-tuned System 2 on Kaggle (3B: D-016, no gain); freeze (D-017). Candidate zero-shot LLMs (qwen3.5:9b, gemma4:e4b, llama3.1:8b) and the 7B fine-tune: probes running 21 Nov, rule ≥ 0.614 on the escalated set.

## Milestone 3 — Adaptive cascade (day 5, Mon 23 Nov; rounds run overnight)
- [x] T3.1 (FR-A2) Buffer table + writes from the cascade.
- [x] T3.2 (FR-A3) `select_cases()` + `test_selection` (gold never read in llm mode).
- [x] T3.3 (FR-A1, A4..A6) `run_rounds()`; retrain from base checkpoint each round; recalibrate; per-round Test eval; `rounds.csv`. **Launch `run-rounds` the evening of day 5.** — done: run `20261121-065047_final_run-rounds-llm`; H4 not supported, LLM label noise 52–57 % (D-019)
- [x] T3.4 Charts 5–6. — charts 5–6 in the rounds folder; web app and deck slide read rounds.csv
- [ ] T3.5 (FR-D4) Low-resource config run — **(stretch)**, first in line if the default loop shows no visible gain.
- [ ] T3.7 (FR-A7, P1) Experiment G (gold labels) — **(stretch)**; can run in parallel with T3.3 overnight if the cache/compute allows.
- [ ] T3.6 (FR-L4, P1) Self-consistency n = 3 — **(cut)**.
- [ ] T3.8 (P2) Learned router / two-seed agreement — **(cut)**.

## Milestone 4 — Delivery (days 6–7, Tue 24 – Wed 25 Nov; presentation ≈ Thu 26 Nov)
- [x] T4.1 Final runs with frozen configs (**1 seed**, stated in the report); fill result tables. — done: final run-static `20261121-052323_final_run-static` + run-rounds (1 seed)
- [x] T4.2 (FR-E4) Error analysis + chart 7; collect 5 good examples for slides (S1 easy, LLM rescue, LLM wrong, human deferral). — done: report §7 (confused pairs, rescues, mistakes, deferrals); examples in the web app and deck
- [x] T4.3 (FR-UI1) Streamlit predict page (day 6). — `app/streamlit_app.py`; LLM toggle auto-disables if Ollama/model is unavailable
- [x] T4.4 (FR-UI2) Streamlit dashboard tab from `results/` — web app (app/web, `serve`) with results, rounds, laboratory; Streamlit kept as fallback
- [x] T4.5 README: setup, commands, results summary. — README results, web app and desktop scripts
- [x] T4.6 Report (see `REPORT_OUTLINE.md`) — report sections 1–9 + Appendix A complete, no TODO left; build with pandoc
- [ ] T4.7 Slides + rehearsal (time it) — day 7.

## Suggested role split
| Role | Tasks |
|---|---|
| Data & System 1 | T0.1–T0.4, T1.1–T1.6, T2.1–T2.3 |
| LLM & routing | T0.5, T1.7–T1.9, T2.4–T2.6 |
| Loop & evaluation | T2.7–T2.8, T3.1–T3.5, T3.7, T4.1–T4.2 |
| Demo & report | T2.9, T4.3–T4.7 (report intro/related work/method can start on day 1) |
