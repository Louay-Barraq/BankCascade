# PRD — Calibrated System 1 / System 2 Cascade for Banking Intent Classification

| Field | Value |
|---|---|
| Project | `banking77-cascade` |
| Type | Academic group project (AI course) |
| Dataset | BANKING77 (PolyAI) — public, CC BY 4.0 |
| Duration | **1 week (19 Nov → ≈ 26 Nov 2026)** — shortened from 4 weeks, see D-007 |
| Status | Draft v1.1 — 19 Nov 2026 (1-week schedule) |
| Related docs | `TECHNICAL_SPEC.md`, `EXPERIMENTS.md`, `LLM_PROMPT.md`, `TASKS.md`, `DECISIONS.md` |

---

## 1. Summary

We build a **cost-aware, calibrated, uncertainty-driven cascade** that classifies banking customer messages into one of 77 intents.

- **System 1** — a small, fast classifier (DistilBERT) answers immediately when its *calibrated* confidence is high.
- **System 2** — a large language model (LLM) is called only for uncertain messages, and must answer with one label from a fixed list.
- **Human review** — when the LLM is also unsure (or returns an invalid answer), the message is deferred to a (simulated) human queue.
- **Learning loop** — informative escalated cases, labelled by the LLM, are selected to retrain System 1, and the threshold is recalibrated after every round. Over time System 1 handles more traffic alone.

The project is evaluated as a research prototype: accuracy, coverage, calibration, cost, latency and improvement across retraining rounds, compared against strong baselines.

## 2. Problem statement

Customer-support systems must route thousands of messages per day. Two common options both have drawbacks:

| Option | Problem |
|---|---|
| Small classifier only | Fast and cheap, but makes confident mistakes on ambiguous or unusual messages. |
| LLM for every message | Better on hard cases, but slow (hundreds of ms to seconds), costly, and wasteful on easy messages. |

BANKING77 is a good test bed: its 77 intents are fine-grained and many are close to each other (`card_arrival` vs `card_delivery_estimate`, `pending_transfer` vs `transfer_not_received_by_recipient`), so there is a natural mix of easy and hard messages.

## 3. Research question & hypotheses

**Main research question**

> Can a calibrated, confidence-based cascade reach accuracy comparable to the best single system while sending only a small fraction of traffic to the LLM, and can selective LLM-assisted retraining reduce LLM usage over time?

| ID | Hypothesis | How it's tested |
|---|---|---|
| H1 | The cascade's accuracy on automatically decided messages is ≥ System 1 alone, with ≤ 30 % of messages escalated. | Baselines A vs E (see `EXPERIMENTS.md`) |
| H2 | Confidence-based escalation beats random escalation at the same escalation rate. | Baselines C vs D/E |
| H3 | Calibration lowers ECE substantially and makes the threshold stable across rounds (it is *not* expected to change accuracy much). | ECE before/after, τ per round |
| H4 | After 3–4 retraining rounds, System 1 coverage at the same target accuracy increases. | Learning-progression results |
| H5 | Training on LLM labels gives most of the gain of training on ground-truth labels. | Experiment G |

## 4. Goals and non-goals

### Goals
1. A working end-to-end cascade (System 1 → calibration → routing → LLM → validation → human queue).
2. A learning loop with selective case selection, retraining and recalibration, run for 3–4 rounds.
3. A rigorous evaluation with all baselines, metrics and charts listed in `EXPERIMENTS.md`.
4. A simple demo (Streamlit) showing the path each message takes and why.
5. A report and slides that answer the research question honestly.

### Non-goals
- Production deployment, authentication, scaling, multi-tenant serving.
- Generating replies to customers (we only classify intent).
- Fine-tuning the LLM itself.
- Building a polished frontend (max ~½ day of UI work).
- Claiming the system is safe for real banking decisions.

## 5. Users and stakeholders

| Persona | Need |
|---|---|
| Professor / jury | A clear research question, sound methodology, convincing results and a working demo. |
| Project team | A clear scope, task split and reproducible pipeline. |
| (Hypothetical) bank support manager | Fast routing of routine messages, lower AI costs, human review only where needed. Used to frame the demo. |

## 6. User stories

| ID | As a… | I want… | So that… |
|---|---|---|---|
| US-1 | support operator (demo) | to type a customer message and see the predicted intent instantly | I can route it |
| US-2 | support operator | to see *which system* decided (S1 / LLM / human) and the confidence | I trust the result |
| US-3 | support manager | to see the share of messages handled without the LLM and the cost saved | I can justify the system |
| US-4 | researcher (team) | to run every experiment from one CLI command with a config file | results are reproducible |
| US-5 | researcher | to compare the cascade against all baselines on the same test set | the evaluation is fair |
| US-6 | researcher | to run N retraining rounds and see how coverage and accuracy evolve | we can test H4 |
| US-7 | jury | to see where the LLM was wrong | the LLM isn't presented as an oracle |

## 7. Functional requirements

Priority: **P0** = must have for the presentation, **P1** = should have, **P2** = nice to have / future work.

### 7.1 Data
| ID | Requirement | Priority |
|---|---|---|
| FR-D1 | Load BANKING77 (10,003 train / 3,080 test, 77 labels) from Hugging Face, with a fallback source if the loading script fails. | P0 |
| FR-D2 | Keep the official test split as **Test**, untouched until evaluation. | P0 |
| FR-D3 | Split the official train set (stratified, fixed seed) into **Train**, **Calibration** and **Stream** (default 60 / 15 / 25 %). | P0 |
| FR-D4 | Support a "low-resource start" option where the initial Train is a smaller fraction, leaving room for the learning loop to help. | P1 |
| FR-D5 | Save splits to disk (`data/splits/*.parquet`) and log their class distributions. | P0 |

### 7.2 System 1
| ID | Requirement | Priority |
|---|---|---|
| FR-S1 | Baseline: TF-IDF + logistic regression. | P0 |
| FR-S2 | Main model: fine-tuned `distilbert-base-uncased` (alternative: MiniLM) producing logits for 77 classes. | P0 |
| FR-S3 | Report per-item latency on CPU. | P0 |
| FR-S4 | Report top-1 and top-5 accuracy (top-5 is needed for the candidate-restricted LLM prompt). | P0 |

### 7.3 Uncertainty & calibration
| ID | Requirement | Priority |
|---|---|---|
| FR-U1 | Compute max-probability, margin (top-1 − top-2) and entropy per item. | P0 |
| FR-U2 | Fit temperature scaling on the **Calibration** split only; report ECE before and after. | P0 |
| FR-U3 | Optional learned router (logistic regression on uncertainty features predicting S1 error), trained on Calibration. | P2 |
| FR-U4 | Optional two-seed agreement signal. | P2 |

### 7.4 Routing
| ID | Requirement | Priority |
|---|---|---|
| FR-R1 | Accept S1 if calibrated confidence ≥ τ (and, optionally, margin ≥ m); otherwise escalate. | P0 |
| FR-R2 | Choose τ on Calibration, either for a target escalation rate or for a target selective accuracy (config option). Never on Test. | P0 |
| FR-R3 | Sweep τ and output the accuracy/coverage table for the risk–coverage curve. | P0 |

### 7.5 System 2 (LLM)
| ID | Requirement | Priority |
|---|---|---|
| FR-L1 | Call an LLM via a provider-agnostic client (Ollama locally by default; any OpenAI-compatible API as an alternative). | P0 |
| FR-L2 | **Candidate-restricted prompt**: the LLM chooses among S1's top-k labels (default k = 5) plus `none_of_these`, with short label descriptions. A full-label mode exists for comparison. | P0 |
| FR-L3 | Force structured JSON output `{label, confidence, rationale}`; validate with a schema; one retry max; invalid → human queue. | P0 |
| FR-L4 | Self-consistency: call the LLM n = 3 times; trust the answer only if ≥ 2 agree. | P1 |
| FR-L5 | Cache every LLM response on disk (keyed by prompt hash + model + params) so experiments can be re-run for free. | P0 |
| FR-L6 | Log latency, tokens (if available) and estimated cost per call. | P0 |

### 7.6 Human review / safe default
| ID | Requirement | Priority |
|---|---|---|
| FR-H1 | Items where the LLM is invalid, untrusted or answers `none_of_these` go to a simulated human queue (SQLite table). | P0 |
| FR-H2 | Deferred items are **never** counted as correct; metrics report automated coverage alongside accuracy. An "oracle human" variant (ground truth for deferred items) is reported separately. | P0 |

### 7.7 Learning loop
| ID | Requirement | Priority |
|---|---|---|
| FR-A1 | Split Stream into R chunks (default R = 4). Each round processes one chunk through the current cascade. | P0 |
| FR-A2 | Store every escalated item in the buffer with: text, S1 prediction, S1 confidence features, LLM label(s), trust flag, ground truth (analysis only), round. | P0 |
| FR-A3 | Selection rule: keep items where the LLM is valid and trusted AND (LLM label ≠ S1 label OR S1 margin < m_sel); cap per class. | P0 |
| FR-A4 | Retrain S1 on Train + all selected items so far (replay, never hard cases only). | P0 |
| FR-A5 | Refit temperature and re-pick τ on the fixed Calibration split after each round. | P0 |
| FR-A6 | Evaluate each round's cascade on Test (reporting only — no decision may use Test results). | P0 |
| FR-A7 | Experiment G: same loop with ground-truth labels instead of LLM labels. | P1 |

### 7.8 Evaluation & reporting
| ID | Requirement | Priority |
|---|---|---|
| FR-E1 | Implement baselines A–G (see `EXPERIMENTS.md`). | P0 (G = P1) |
| FR-E2 | Compute all metrics in `EXPERIMENTS.md` §4 and save them as CSV/JSON in `results/`. | P0 |
| FR-E3 | Generate all charts in `EXPERIMENTS.md` §5 as PNG. | P0 |
| FR-E4 | Error analysis: most-confused intent pairs before/after escalation; examples where the LLM was wrong. | P1 |

### 7.9 Demo
| ID | Requirement | Priority |
|---|---|---|
| FR-UI1 | Streamlit page: input box → predicted intent, path taken (S1 / LLM / human), calibrated confidence, top-5 candidates, LLM rationale, latency. | P0 |
| FR-UI2 | Dashboard tab: routing distribution, cost vs LLM-only, learning progression charts loaded from `results/`. | P1 |
| FR-UI3 | Slider to change τ live and see coverage/accuracy update (from the precomputed sweep). | P2 |

## 8. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 Reproducibility | Fixed seeds; every run writes its config + git hash to `results/<run_id>/`. One CLI command per experiment. |
| NFR-2 Hardware | System 1 training fits on free Colab/Kaggle GPU (T4) in < 15 min; inference runs on CPU. LLM runs locally via Ollama (7B on 16 GB RAM, or 3B fallback) or via a cheap API. |
| NFR-3 Latency | System 1 < 50 ms per message on a laptop CPU (batch = 1). |
| NFR-4 Budget | ≈ $0. Total LLM calls bounded by caching; estimated API cost reported even when running locally. |
| NFR-5 Code quality | Python 3.11, type hints, small modules, config-driven, unit tests for metrics/calibration/selection/routing. |
| NFR-6 Data hygiene | Test and Calibration never enter training. Enforced by code assertions on item IDs. |
| NFR-7 Honesty | Terminology: "LLM-assisted active learning", not "distillation". Deferred ≠ correct. LLM accuracy always reported. |

## 9. Success metrics (targets for the presentation)

Targets are goals, not guarantees; we report whatever we measure.

| Metric | Target |
|---|---|
| System 1 accuracy (full Train) | ≥ 90 % (published BERT-class results on BANKING77 are ≈ 93 %) |
| ECE after temperature scaling | ≥ 50 % lower than before |
| Escalation rate at the chosen τ | ≤ 30 % |
| Cascade accuracy on decided items | > System 1 accuracy |
| Deferral rate | ≤ 5 % |
| Cost per 1,000 messages | ≥ 70 % lower than LLM-only |
| Coverage gain after 4 rounds (same target accuracy) | positive and visible on the chart |
| Complete pipeline runs end-to-end from one command | yes |

## 10. Key risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **The LLM is worse than DistilBERT on 77-way zero-shot classification.** | High | High | Candidate-restricted prompt (S1 top-5 + descriptions + few-shot examples). What matters is LLM accuracy *on escalated items*, not overall. Measure on day 2 (go/no-go). |
| Local 7B model too slow / RAM too small | Medium | Medium | Use 3B model, or a cheap API; caching. |
| Loading script for `PolyAI/banking77` fails with new `datasets` versions | Medium | Low | Fallback: parquet branch or `mteb/banking77` mirror (see spec). |
| Learning loop shows no gain because S1 is already strong | Medium | Medium | Low-resource-start option (FR-D4); report coverage at fixed accuracy, not just accuracy. |
| LLM label noise hurts retraining | Medium | Medium | Trust filter + Experiment G quantifies it. |
| Scope creep (UI, extra features) | High | Medium | P0 first; P2 only after all P0 charts exist. |
| Accidental test leakage | Low | High | ID-based assertions + code review checklist. |

## 11. Milestones

Schedule compressed to one week (D-007). Long LLM runs go overnight.

| Day(s) | Dates | Milestone | Exit criteria / go-no-go |
|---|---|---|---|
| 1–2 | Thu 19 – Fri 20 Nov | Repo + data + System 1 + LLM feasibility | Splits saved; TF-IDF & DistilBERT trained; LLM accuracy measured on 200 low-confidence Calibration items. **Go** if LLM (candidate-restricted) beats S1 on those items. |
| 3–4 | Sat 21 – Sun 22 Nov | Static calibrated cascade | Calibration, routing, LLM + validation, human queue; baselines A–E; risk–coverage curve. LLM-only baseline started night of day 3. |
| 5 | Mon 23 Nov | Adaptive cascade | Loop code done; 4 rounds run overnight; learning-progression chart. (Stretch: Experiment G, low-resource run.) |
| 6–7 | Tue 24 – Wed 25 Nov | Delivery | Final runs, all charts, error analysis, Streamlit predict page, report, slides, rehearsal. Presentation ≈ Thu 26 Nov. |

Descoped for the 1-week schedule: self-consistency (FR-L4), learned router / two-seed agreement (FR-U3/U4), ablations, multi-seed results, dashboard tab (FR-UI2) and τ slider (FR-UI3) are future work. Experiment G (FR-A7) and the low-resource run (FR-D4) are stretch goals.

## 12. Deliverables

1. Git repository with code, configs, tests and README.
2. `results/` with metrics CSV/JSON and charts for every experiment.
3. Streamlit demo.
4. Written report (outline in `REPORT_OUTLINE.md`).
5. Presentation slides.

## 13. Open questions

- Exact presentation date and expected report format (professor).
- Team size and role assignment (fill in `TASKS.md`).
- Local LLM vs API: decide after the day-1 hardware test (dev machine: M1, 16 GB RAM).
- Does the professor want an LLM-only baseline on the full test set (3,080 calls)? Full-label prompts are long (~77 labels); on an M1 this may take many hours. Team decision needed: full set overnight, a fixed stratified test subsample, or the 3B model / an API for this baseline.

## 14. Glossary

| Term | Meaning |
|---|---|
| System 1 (S1) | Small fast classifier (DistilBERT). |
| System 2 (S2) | LLM used for hard cases. |
| Calibration | Adjusting confidence so 0.9 means ≈ 90 % correct (temperature scaling). |
| ECE | Expected Calibration Error. |
| τ (tau) | Confidence threshold for accepting S1. |
| Coverage | Share of items accepted by a component without escalation. |
| Deferral | Sending an item to the human queue. |
| Round | One pass of: process stream chunk → select → retrain → recalibrate → evaluate. |
| Candidate-restricted prompt | LLM chooses among S1's top-k labels instead of all 77. |
