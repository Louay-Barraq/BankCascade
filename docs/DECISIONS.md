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

## D-009 — S1 epochs 5 → 8 (2026-11-20)
Context: with 5 epochs DistilBERT reached 0.885 accuracy on Calibration (PRD target ≥ 0.90) and its dev loss (dev slice of Train) was still decreasing at the last epoch (0.574 → 0.500 → 0.479).
Decision: `s1.epochs: 8`. Early stopping (best dev-loss epoch, patience 2) still guards against overfitting. The decision is based on the Train dev-slice loss curve; Calibration accuracy is only reported.
Alternatives: keep 5 (under target); 10+ epochs (each round of the learning loop retrains S1, so training time multiplies by 5).
Consequences: ~12.6 min per training run on the M1 (~50 min of training for 4 rounds). The 5-epoch model and its calibration are overwritten.
Result: calib accuracy 0.885 → 0.894, macro-F1 0.875 → 0.891, top-5 0.983 → 0.982. **Side effect:** the 8-epoch model is already close to calibrated — T = 0.99, ECE (calib) 0.025 → 0.023 — whereas the 5-epoch model was under-confident (T = 0.78, ECE 0.068 → 0.017). The raw and calibrated thresholds are now almost equal (τ_raw 0.933 vs τ 0.936), so systems D and E will route nearly the same items. We keep 8 epochs (picking epochs to make calibration look useful would be tuning for a hypothesis) and report the 5- vs 8-epoch calibration contrast as a finding for H3 (team to confirm).

## D-010 — Presentation and brand (2026-11-20)
Context: the professor imposed an 8-part presentation plan (Introduction, Problématique, Choix du sujet, État de l'art, Étude comparative, Partie expérimentale, Conclusion et perspectives, Références); 10 minutes, 2 presenters. A custom web app will later replace the Streamlit demo and must share the presentation's look.
Decision: presentation and app UI in **French** (code, docs and report stay English). Product name **BankCascade**. Visual direction "calm fintech, light" (off-white, deep navy, teal accent, blue/amber/red route colours, Inter). PowerPoint with Morph transitions. Speakers alternate every two parts: A = 1–2, B = 3–4, A = 5–6, B = 7–8. Design tokens live in `design/tokens.json` (single source) with `design/tokens.css` and the PowerPoint theme derived from it; rules in `design/DESIGN_BOOK.md`.
Consequences: teal and amber fail WCAG AA as text on white (3.4:1, 3.2:1), so text and filled buttons use the darker -700 variants; the base tones are for fills, charts and large shapes only.

## D-011 — Day-2 go/no-go: NO-GO as specified, with a complementarity finding (2026-11-20)
Context: `llm-probe` (run `20261120-005650_default_llm-probe`) on the 200 Calibration messages where the 8-epoch S1 is least confident (max calibrated confidence ≤ 0.79), qwen2.5:7b-instruct, prompt v1, k = 5.
Result: S1 accuracy 0.470; LLM restricted to S1's top-5 **0.470** (tie); LLM over all 77 intents 0.370. S1 top-5 recall 0.895. Invalid LLM output 0 % in both modes (constrained decoding works). The LLM marked 95.5 % of its top-5 answers as trusted, so the self-reported-confidence trust rule barely filters (accuracy on trusted 0.492). Mean LLM latency 6.1 s (top-5) and 10.6 s (77 labels) per message on the M1.
Decision: by the pre-registered criterion (candidate-restricted LLM accuracy **>** S1 accuracy) this is **NO-GO** for v1 as specified.
Finding: the two models are complementary — on these 200 messages S1 alone is right on 45, the LLM alone on a different 45, both on 49, neither on 61 (oracle 0.695). When the LLM agrees with S1 (38 %) they are right 64.5 % of the time; when they disagree each is right only 36 %. The LLM therefore carries information S1 lacks, but the v1 trust rule cannot extract it.
Next steps (EXPERIMENTS §2 order, all evaluated on Calibration only; team to choose): (a) prompt v2 — more examples per label and hand-written descriptions for the confusable intents; (b) a stronger LLM (the already-installed qwen3.5:4b, or a hosted API); (c) k = 3; (d) an agreement-based trust rule (accept when LLM = S1, defer on disagreement), which raises accuracy on decided messages but raises the deferral rate above the PRD's 5 % target. Reporting the negative result honestly is acceptable either way (H1/H2 may not hold).

## D-012 — Speed settings for the desktop GPU (2026-11-20)
Context: the remaining runs need thousands of LLM calls; the Windows desktop (GTX 1660 Super, 6 GB) will run them (setup in `docs/SETUP_WINDOWS.md`).
Decision: (1) `llm.concurrency` — escalated items and probe items are sent to the LLM in parallel threads (default 1; 2 in `config/desktop.yaml`, matching `OLLAMA_NUM_PARALLEL=2`); order and results are unchanged (unit-tested: parallel = sequential decisions; probe on cached items reproduces the original labels). (2) `llm.num_ctx: 2048` (prompts ≤ ~1,200 tokens) and `llm.keep_alive: 30m` sent to Ollama. (3) `run-rounds` unloads the Ollama model before each S1 retraining so both fit in 6 GB. (4) UTF-8 console on Windows, CUDA device logging, and a NaN/inf guard suggesting `s1.amp=false` (fp16 overflow risk on GTX 16xx).
Consequences: no change to any metric definition or result. Caveat: with several parallel requests the server batches them, which can change greedy outputs very slightly versus one-at-a-time; since every answer is cached on first use, reruns stay identical. `num_ctx` and `keep_alive` are not part of the cache key (they do not change answers for prompts that fit).

## D-013 — Where the LLM runs: desktop, qwen2.5:7b, one slot (2026-11-20)
Context: step 1 of the handoff — measure the desktop's per-call LLM latency before the long runs (open decision 3).
Measurement: run `20261120-152228_default_llm-probe-latency` (renamed so the deck keeps reading the reference probe), 20 uncached Calibration items, `concurrency=1`. Ollama server config confirmed in its log: flash attention on, KV cache q8_0, `NUM_PARALLEL=1`, context 2048. Median **3.7 s** per top-5 call and **7.4 s** per 77-label call (first call 24 s = model load), vs 6.1 s / 10.6 s on the M1. `ollama ps`: 16 % CPU / 84 % GPU (5.0 GB model + KV cache vs 6 GB card shared with the desktop). The 200 cached items reproduced the Mac labels exactly. No timeouts at `llm.timeout_s: 30`.
Decision: run all remaining LLM work on the desktop with qwen2.5:7b-instruct, `--set llm.concurrency=1`. Keep the 7B model (switching to 3B, which fits fully at ~4× the speed, would change results and invalidate the cache).
Consequences: planning estimates — a 200-item candidates-only probe ≈ 13 min; `run-rounds` ≈ 3.5–4 h; `run-static` without B/B′ ≈ 1 h; B/B′ on full Test (~6,000 calls, half 77-label) ≈ 10 h+.
