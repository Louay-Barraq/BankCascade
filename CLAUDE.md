# CLAUDE.md — instructions for working in this repo

## What this project is
A student research prototype: a **calibrated System 1 / System 2 cascade** for BANKING77 intent classification (77 intents).
Small fast model (DistilBERT) → temperature-scaled confidence → accept, or escalate to an LLM (Ollama, constrained JSON) → if the LLM is unsure, defer to a simulated human queue → selected LLM-labelled hard cases retrain the small model over several rounds.
Deadline: **1 week** — work started 19 Nov 2026, presentation ≈ 26 Nov 2026 (see D-007). Ruthlessly P0-first; long LLM runs go overnight. Team of students; correctness and clear results matter more than features.

## Read these first (in this order)
1. `docs/PRD.md` — scope, requirements (FR-xx), priorities (P0/P1/P2), success metrics.
2. `docs/TECHNICAL_SPEC.md` — architecture, repo layout, interfaces, algorithms, CLI.
3. `docs/EXPERIMENTS.md` — splits, baselines A–G, metric definitions, charts.
4. `docs/LLM_PROMPT.md` — System 2 prompt, JSON schema, trust rule.
5. `docs/TASKS.md` — backlog by milestone. Work through it in order; tick tasks off as you finish them.
6. `docs/DECISIONS.md` — append an entry whenever you make or change a significant decision.

## Golden rules (never break these)
1. **No leakage.** Test and Calibration IDs never enter training, early stopping, prompt development or selection. Call `assert_disjoint()` before every training run. Early stopping uses a dev slice of Train.
2. **Nothing is tuned on Test.** τ, temperature, router, prompt, selection rule → Calibration only. Test is for reporting.
3. **Deferred ≠ correct.** Human-queue items are never counted as correct in the main metrics.
4. **Selection never reads gold labels** unless `loop.label_source == "gold"` (Experiment G). Keep the unit test green.
5. **LLM output is always validated** against the per-request schema; invalid → one retry → human queue.
6. **Every LLM call goes through the cache** (`artifacts/llm_cache/`). Never call the LLM in a loop without it.
7. **Config-driven.** No magic numbers in code; add new parameters to `config/default.yaml` and `config.py`.
8. Terminology: "LLM-assisted active learning", never "distillation".

## Conventions
- Python ≥ 3.11 (Mac venv uses 3.14, see D-008), type hints everywhere, small modules under `src/cascade/`, dataclasses/pydantic for records.
- Core logic lives in `src/`; notebooks (e.g. Colab training) only import and call it.
- Every experiment = one CLI command → `results/<run_id>/` with resolved config, git hash, metrics.json, CSVs, plots.
- Seeds via `cascade.utils.set_seed(cfg.seed)` at the start of every command.
- Tests in `tests/` with pytest; add a test for every metric, calibration, threshold and selection function.
- Format/lint: `ruff format . && ruff check .`
- Keep the Streamlit app thin: it reads models from `artifacts/` and results from `results/`; no training logic in the app.

## Commands
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
ollama pull qwen2.5:7b-instruct           # or qwen2.5:3b-instruct on low-RAM machines

python -m cascade.cli prepare-data  --config config/default.yaml
python -m cascade.cli train-s1      --config config/default.yaml --model distilbert
python -m cascade.cli llm-probe     --config config/default.yaml --n 200
python -m cascade.cli run-static    --config config/default.yaml
python -m cascade.cli run-rounds    --config config/default.yaml
python -m cascade.cli plots         --run results/<run_id>
pytest -q
streamlit run app/streamlit_app.py
```

## Build order
Follow `docs/TASKS.md` milestones 0 → 4. Finish all P0 tasks of a milestone before any P1/P2 task.
The day-2 **go/no-go** (`llm-probe`) must be done before building the rest of System 2 — record the result in `DECISIONS.md`.

## Definition of done (per task)
- Code + type hints + docstring for public functions.
- Unit test where the spec lists one; `pytest -q` passes; `ruff check .` clean.
- If it produces results: written to `results/<run_id>/` via the standard run folder.
- `docs/TASKS.md` ticked; `docs/DECISIONS.md` updated if a decision was made.

## Ask the team before
- Changing the evaluation protocol, splits, or metric definitions.
- Adding a new heavy dependency or switching away from Ollama/DistilBERT.
- Spending time on P2 features or UI polish while P0 items are open.

## Hardware notes
- DistilBERT training: free Colab/Kaggle T4 GPU (≈ 5–10 min per run) or local Apple MPS; inference on CPU is fine.
- Dev machine: Apple M1, 16 GB RAM. Ollama 7B fits but is slow (seconds per call) — rely on the cache and overnight runs; 3B is the fallback.
- If `PolyAI/banking77` fails to load (loading-script deprecation), use `revision="refs/convert/parquet"` or the `mteb/banking77` mirror — see `TECHNICAL_SPEC.md` §4.1.
