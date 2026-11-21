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

## D-014 — NO-GO fixes on the escalated set: prompt v2 and the agreement trust rule (2026-11-20)
Context: D-011 options (a) and (d). The probe now runs on the **375** least-confident Calibration items — exactly the 25 % the cascade escalates at τ — and reports a cascade-level estimate per trust rule (items outside the probe accepted with S1's label; deferred ≠ correct). Calibration only.
Results (qwen2.5:7b, candidates mode, k = 5; runs `20261120-154055_v1-escalated_llm-probe`, `20261120-155104_prompt_v2_llm-probe`):

| | LLM acc. (escalated) | S1 acc. (escalated) | Cascade, self-confidence rule: acc. on decided / coverage | Cascade, agreement rule: acc. on decided / coverage | S1 alone |
|---|---|---|---|---|---|
| prompt v1 | 0.549 | 0.637 | 0.878 / 99.3 % | 0.954 / 87.6 % | 0.894 / 100 % |
| prompt v2 | **0.584** | 0.637 | 0.892 / 98.7 % | **0.955 / 88.3 %** | 0.894 / 100 % |

Other v2 numbers: `none_of_these` 5.1 %, invalid 0 %, agree rate 53 % (accuracy when agreeing 0.819), oracle 0.787, mean latency 5.4 s (longer prompt). On the whole escalated set S1's top-5 recall is 0.936.
Findings: (1) Prompt v2 (hand-written descriptions for all 77 intents + 4 examples) gains +3.5 points but the zero-shot LLM is still **below** S1 on the escalated messages, so the self-confidence cascade does not beat S1 alone (H1 fails as specified). (2) The agreement rule turns the complementarity into accuracy — 0.955 on decided messages — at the price of 11.7 % deferral overall (PRD target ≤ 5 %).
Decision: prompt v2 replaces v1 for the zero-shot LLM (better on Calibration, no protocol change); use `config/prompt_v2.yaml` until the models are frozen, then fold the chosen setup into `default.yaml`. `llm.trust_rule` stays configurable (default `self_confidence`); which rule the main results use is a **team decision** because it trades accuracy against the deferral target. Next lever: fine-tuning the LLM on Train (D-016), evaluated with this same probe.

## D-015 — S1 encoder: keep DistilBERT (RoBERTa +0.3 points; DeBERTa-v3 diverged) (2026-11-20)
Context: can a larger encoder improve S1 enough to be worth its cost? Rule fixed before running: same split, epochs (8), batch, schedule and early stopping; a-priori learning rate 2e-5 for the larger models; select on **Calibration** accuracy only; adopt only if the gain is **≥ 1 point**, otherwise keep DistilBERT (each learning-loop round retrains S1, so training time multiplies by 5).
Results (desktop GTX 1660 Super):

| Encoder | Calib acc. | Macro-F1 | Top-5 | T | ECE before → after | τ | Selective acc. at 25 % escalation | Training time |
|---|---|---|---|---|---|---|---|---|
| DistilBERT (D-009) | 0.894 | 0.891 | 0.982 | 0.99 | 0.025 → 0.023 | 0.936 | 0.980 | ~13 min on the M1 |
| RoBERTa-base (`s1_roberta`) | **0.897** | 0.896 | 0.983 | 0.81 | 0.063 → 0.024 | 0.941 | 0.977 | 47 min (AMP) |
| DeBERTa-v3-base (`s1_deberta`) | — | — | — | — | — | — | — | loss became NaN in epoch 1 even in fp32 (forward pass at init is finite on CPU and GPU) |

Decision: **keep DistilBERT** as S1. RoBERTa's +0.3 points (macro-F1 +0.6) is within the noise of a 1,500-item split and below the pre-set threshold, at ~3.5× the training time and ~5× the CPU inference cost. DeBERTa-v3 was not debugged further (time budget).
Finding for H3: RoBERTa trained for 8 epochs at lr 2e-5 is clearly **under-confident** (T = 0.81, ECE 0.063 → 0.024), whereas the 8-epoch DistilBERT is already near-calibrated — together with the 5-epoch DistilBERT (D-009, T = 0.78) this shows that whether temperature scaling matters depends on the model and its training length; worth one sentence in the report.
Consequences: run folders `20261120-162537_s1_roberta_train-s1-roberta`, `20261120-171543_s1_roberta_calibrate`; the RoBERTa model stays in `artifacts/models/roberta_…_r0` (not used). `config/s1_roberta.yaml` / `s1_deberta.yaml` stay for reproducibility.

## D-016 — Fine-tuned System 2 LLM (QLoRA, Kaggle): no meaningful gain; keep zero-shot 7B + prompt v2 (2026-11-20)
Context: D-014 left the zero-shot LLM below S1 on the escalated messages. We fine-tuned **Qwen2.5-3B-Instruct** with QLoRA (Unsloth, r = 16, 1 epoch, lr 2e-4, packing on, free Kaggle T4, ~35 min) on chats built from the **Train split only** (`export-ft-data`: exact System 2 prompt with the v2 descriptions and no examples; candidates = gold + S1's 4 most similar other intents; 10 % `none_of_these` targets), exported to GGUF q4_k_m and served by the local Ollama as `bankcascade-qwen3b` (`docs/FINETUNE_KAGGLE.md`). Smoke test on 200 chats of the Train dev slice: accuracy 0.735, valid JSON 100 %.
Results on the 375 escalated Calibration items (same probe as D-014):

| System 2 | LLM acc. | `none_of_these` | Cascade, self-confidence: acc. / coverage | Cascade, agreement: acc. / coverage | Latency |
|---|---|---|---|---|---|
| 7B zero-shot, prompt v1 | 0.549 | 2.9 % | 0.878 / 99.3 % | 0.954 / 87.6 % | 5.1 s |
| **7B zero-shot, prompt v2** | **0.584** | 5.1 % | 0.892 / 98.7 % | **0.955 / 88.3 %** | 5.4 s |
| 3B zero-shot, prompt v2 | 0.464 | 10.4 % | 0.873 / 97.4 % | 0.952 / 86.1 % | 2.1 s |
| 3B fine-tuned (`ft1`) | 0.475 | 16.5 % | 0.890 / 95.9 % | 0.951 / 87.0 % | **1.0 s** |

(S1 on the same items: 0.637; S1 alone on all Calibration: 0.894.)
Findings: fine-tuning moved the 3B by only +1.1 points (within noise) and made it over-use `none_of_these` and always claim "high" confidence. Model size matters more than fine-tuning here (3B → 7B zero-shot: +12 points). Likely reason: Train messages are mostly easy, while the cascade escalates exactly the ambiguous (and partly mislabelled) ones, so supervised data from Train teaches little about the decisions System 2 actually has to make. The fine-tuned 3B is 5× faster than the 7B at equal cascade accuracy under the agreement rule (0.951 vs 0.955), which is its only advantage.
Decision: System 2 stays **qwen2.5:7b-instruct, zero-shot, prompt v2** (`config/prompt_v2.yaml`). The fine-tuning pipeline stays in the repo (reproducible, reported as a negative result). A 7B fine-tune (2–3 epochs, no packing) is possible on Kaggle but not planned: expected gain small given the 3B result, and it would push the model freeze past the weekend.

## D-017 — Model freeze and static-experiment settings (2026-11-20)
Decision (team, 2026-11-20): (1) **Freeze**: S1 = DistilBERT 8 epochs (D-015); System 2 = qwen2.5:7b-instruct zero-shot, **prompt v2** (D-014/D-016), now the defaults in `config/default.yaml` (`prompt_version: v2`, `few_shot_examples_per_label: 4`, `paths.label_descriptions: config/label_descriptions_v2.yaml`). (2) **Both trust rules are reported**: `run-static` adds **E′** = the calibrated cascade with the other trust rule (agreement when the config uses self-confidence), served from the same LLM cache at no extra cost; the main table shows E (self-confidence, as specified) and E′ (agreement) side by side, and the accuracy-vs-deferral trade-off is a finding. (3) **B/B′ budget**: `eval.llm_only_max_items: 770` — a stratified Test subsample with 10 messages per intent (seed 42); A′, E and E′ are also reported on exactly that subsample (rows tagged `[B subsample]`), so the LLM-only comparison is like-for-like.
Optional follow-up agreed in principle: a 7B QLoRA fine-tune may run on Kaggle in parallel; it replaces the frozen System 2 only if its escalated-set accuracy beats 0.584 by **≥ 3 points** (rule fixed before seeing the result), in which case the LLM parts of `run-static` are rerun.
Consequences: PRD open question on B's budget is closed; with 1 seed and n = 770 the B/B′ numbers carry roughly ±1.5–2 points of sampling error — say so in the report.

## D-018 — System 2 = fine-tuned Qwen2.5-7B; fusion trust rule; final static settings (2026-11-21)
Context: D-017 pre-registered the rule "a candidate replaces qwen2.5:7b + prompt v2 only if its LLM accuracy on the 375 escalated Calibration items is ≥ 0.614". Candidates probed the night of 21 Nov (same probe, candidates mode, `think=false` for thinking models):

| System 2 | LLM acc. | Latency | Rule |
|---|---|---|---|
| **bankcascade-qwen7b** (QLoRA, 2 epochs, no packing, prompt ft1) | **0.621** | 2.9 s | ✓ |
| gemma4:e4b (zero-shot, v2) | 0.589 | 2.6 s | ✗ |
| qwen2.5:7b (zero-shot, v2, frozen in D-017) | 0.584 | 5.4 s | — |
| llama3.1:8b (zero-shot, v2) | 0.555 | 6.3 s | ✗ |
| qwen3.5:9b (zero-shot, v2) | — | ~15 s (does not fit 6 GB; run died at 47/375) | ✗ |

Decision 1: **System 2 = `bankcascade-qwen7b`** (`config/final.yaml`). Fine-tuning helped at 7B (+3.7 points over zero-shot 7B) where it did not at 3B (D-016), and it halves the latency (no few-shot examples in the prompt).

Finding / decision 2 — **fusion trust rule** (`llm.trust_rule: fusion`, `routing/fusion.py`, tests). On an escalated message, S1's top-1 label competes with the LLM's label: score(S1) = p_S1(top-1), score(LLM) = p_S1(LLM label) + w; the higher score wins; no usable LLM answer → S1's label; optional deferral below a score threshold. w = **0.5**, chosen on the Calibration probes (grid 0, 0.1, 0.2, 0.3, 0.5, 1.0; best for both 7B variants). Calibration, all 1,500 items: S1 alone 0.894; self-confidence 0.892; agreement 0.955 on decided at 11.7 % deferred; **fusion 0.905 with 0 % deferred** (FT 7B; 0.904 with zero-shot 7B, 0.907 with gemma4 — with fusion the choice of LLM matters little); fusion with a 5 % human budget 0.929 on decided (threshold `fusion_min_score` = **0.7429**, the 5 % quantile of the fusion score on the FT-7B probe). It exploits the complementarity found in D-011: when the two disagree, S1's own probability of the LLM's label says whether the LLM is plausibly right.
Decision 3: run-static reports E (self-confidence, the rule as specified), E′ (agreement), **E″ (fusion)** and **E‴ (fusion + 5 % budget)** on the same cached answers. Baseline B (77 labels) is not rerun with the fine-tuned model (never trained on that prompt; ~1.5 h): B is quoted from run `20261120-193220` (zero-shot 7B, 0.670), labelled as such (`eval.run_llm_only_full: false`).
Consequences: the main H1 test uses E as pre-specified; E″ is reported as the improvement found on Calibration (a post-hoc rule, chosen without Test). The learning loop (`run-rounds`) uses the configured rule (self-confidence) for its own decisions, as in the protocol.

## D-019 — Learning loop result: H4 not supported; diagnosis recorded, protocol unchanged (2026-11-21)
Context: `run-rounds` with the final setup (run `20261121-065047_final_run-rounds-llm`, 4 rounds, self-confidence rule, selection as specified in TECHNICAL_SPEC: trusted LLM label and informative — LLM ≠ S1 or S1 margin < 0.2 — ≤ 30 per intent).
Result (Test): S1 accuracy 91.33 % (round 0) → 91.33 % (round 4); S1 coverage at the 97 % target 83.8 % → 83.6 %; cascade accuracy, deferred = wrong, 91.40 % → 90.49 %; 192 cases added in total with **52–57 % LLM label noise** every round; T and τ stable (0.91–0.99, 0.921–0.936).
Diagnosis (gold read after the fact from the buffer, never by the selection): 46 of the 52 round-1 cases were LLM–S1 disagreements, where the LLM is right 48 % of the time; agreeing cases (81 % correct) are excluded as uninformative.
Decision: report H4 as not supported, with the diagnosis; no change to the protocol after seeing Test (no re-run with a different selection rule before the deadline). Proposed in future work: learn from human labels on disagreements; trust LLM labels for training only with independent support (fusion score, self-consistency, a second model); Experiment G as the noise-free bound.
