# Decision Log

One entry per significant decision. Newest at the bottom. Format:

```
## D-XXX — Title (YYYY-MM-DD)
Context: why a decision was needed
Decision: what we chose
Alternatives: what we rejected and why
Consequences: what this changes
```

---

## D-001 — Dataset: BANKING77 (2026-11-19)
Context: no private data; need fine-grained classification with natural easy/hard mix.
Decision: BANKING77 (10,003 train / 3,080 test, 77 intents, CC BY 4.0).
Alternatives: TSAC (Tunisian dialect; more original but LLM dialect skill unproven), MASSIVE, Civil Comments.
Consequences: English-only; originality must come from rigorous evaluation of the cascade.

## D-002 — Keep official test split as Test; split train into Train / Calibration / Stream (2026-11-19)
Decision: 60 / 15 / 25 % stratified split of the official train set.
Consequences: Calibration is never used for training or early stopping; S1 early stopping uses a 10 % slice of Train.

## D-003 — Candidate-restricted LLM prompt (2026-11-19)
Context: 7B LLMs are often weaker than fine-tuned BERT models at 77-way zero-shot intent classification.
Decision: LLM chooses among S1's top-5 (shuffled) + `none_of_these`, with descriptions and 2 train examples per label.
Alternatives: full 77-label prompt (kept as baseline B and ablation).
Consequences: depends on S1 top-5 recall (measure it); escalation can't fix cases where the gold label is outside top-5 — those should end up as `none_of_these` → human.

## D-004 — Retrain S1 from the pretrained checkpoint each round (2026-11-19)
Decision: each round fine-tunes from `distilbert-base-uncased` on Train + all selected cases so far.
Alternatives: continue fine-tuning the previous round's model (faster, but risks drift and forgetting).
Consequences: ~5–10 min per round on a T4.

## D-005 — Deferred items are never counted correct (2026-11-19)
Decision: main metric = accuracy on decided items, always shown with automated coverage; oracle-human accuracy reported separately.

## D-006 — Terminology (2026-11-19)
Decision: call the loop "LLM-assisted active learning" / "LLM-labelled hard-case augmentation", not "distillation".

## D-007 — Deadline shortened from 4 weeks to 1 week (2026-11-19)
Context: the presentation is now ≈ 26 Nov 2026 instead of mid-December.
Decision: keep the research question, evaluation protocol, splits and metrics unchanged; compress milestones 0–4 into days (see `TASKS.md`, PRD §11). Descope self-consistency (FR-L4), learned router / two-seed agreement (FR-U3/U4), ablations, multi-seed results and the Streamlit dashboard/slider (FR-UI2/UI3) to future work. Experiment G (FR-A7) and the low-resource run (FR-D4) become stretch goals. Long LLM runs (LLM-only baseline, per-round Test evaluation) run overnight.
Alternatives: keep full scope (not feasible in one week); drop the learning loop entirely (removes H4, the most distinctive part of the project).
Consequences: H5 is only tested if Experiment G finishes; results are reported with 1 seed and the report says so. The team still has to decide how to run the LLM-only baseline B within the time budget (open question in PRD §13).

## D-008 — Environment: Python 3.14, auto device, DistilBERT repo id (2026-11-19)
Context: the Mac only has Python 3.14; the team desktop has a GTX 1660 Super (CUDA); the short HF id `distilbert-base-uncased` now returns 404.
Decision: support Python ≥ 3.11 (developed on 3.14: torch 2.15, transformers 5.23, datasets 5.2 all install fine). `s1.device: auto` picks cuda → mps → cpu; mixed precision only on CUDA (`s1.amp`). Pretrained id is `distilbert/distilbert-base-uncased`. S1 training is a plain PyTorch loop (no `Trainer`) so it behaves the same on all three devices; "early stopping" = keep the epoch with the lowest dev loss on the Train dev slice, patience `s1.patience`.
Alternatives: install Python 3.11 (unnecessary download on a slow connection); HF `Trainer` (more version-sensitive across transformers 4/5).
Consequences: `data/` and `artifacts/` are gitignored; on the desktop, install the CUDA build of torch first (README). Copy `artifacts/models` and `artifacts/llm_cache` between machines to avoid retraining / re-querying the LLM.
