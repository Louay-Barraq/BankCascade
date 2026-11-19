# Experiment Protocol — banking77-cascade

Rules that apply to every experiment:
1. **Test is touched only for final reporting.** No hyperparameter, threshold, prompt or selection rule may be chosen using Test results.
2. τ, T and the optional router are fitted on **Calibration** only.
3. Every experiment = one CLI command + one config file → one `results/<run_id>/` folder.
4. Seeds: report mean ± std over 3 seeds for the main results if time allows (S1 training seed); otherwise 1 seed and say so.
5. Deferred (human) items are never counted as correct.

---

## 1. Data splits

| Split | Source | Size (default) | Use |
|---|---|---|---|
| Train | official train, 60 % | ≈ 6,000 | S1 training (+ 10 % internal dev slice for early stopping) |
| Calibration | official train, 15 % | ≈ 1,500 | temperature, τ, router, prompt development |
| Stream | official train, 25 % | ≈ 2,500 | simulated traffic for the learning loop, 4 chunks of ≈ 625 |
| Test | official test | 3,080 | final numbers only |

Low-resource variant (`config/low_resource.yaml`): initial Train = 30 % of the Train split (≈ 1,800). Run the learning loop in both settings.

## 2. Day-2 feasibility probe (go/no-go)

Command: `cascade llm-probe --n 200`

1. Train DistilBERT on Train.
2. Take the 200 **Calibration** items with the lowest S1 confidence.
3. Run the LLM in candidate-restricted mode (top-5) and in full-label mode.
4. Report on these 200 items: S1 accuracy, LLM accuracy (both modes), S1 top-5 recall, invalid-output rate, mean latency.

**Go** if candidate-restricted LLM accuracy > S1 accuracy on these items. Otherwise try (in order): add few-shot examples, larger model / API, k = 3, and record in DECISIONS.md.

## 3. Systems compared (all on the same Test set)

| ID | System | Description |
|---|---|---|
| A | S1 only (TF-IDF) | Classic baseline |
| A' | S1 only (DistilBERT) | Main small-model baseline |
| B | LLM only | Every test item to the LLM (full-label mode, since no S1 exists in this baseline). Also report candidate-restricted-with-S1-top-5 as B'. |
| C | Random escalation | Escalate a random subset with the same rate as E |
| D | Raw-confidence cascade | Uncalibrated softmax, τ chosen on Calib for the same target escalation rate |
| E | Calibrated cascade + human path | Main static system |
| F | Adaptive cascade | E after rounds 1..R of the learning loop |
| G | Adaptive cascade, gold labels | Same as F but selected cases use ground-truth labels (upper bound for H5) |

Ablations (P1): margin rule on/off; self-consistency n = 1 vs 3; k = 3 / 5 / 10; with/without few-shot examples.

## 4. Metrics

| Metric | Definition |
|---|---|
| Accuracy | correct / N (for single systems) |
| Macro-F1 | mean F1 over 77 classes |
| S1 coverage | N route=S1 / N |
| Escalation rate | N sent to LLM / N |
| Deferral rate | N route=HUMAN / N |
| Automated coverage | 1 − deferral rate |
| Cascade accuracy (decided) | correct among route ∈ {S1, LLM} / N decided |
| Cascade accuracy (oracle human) | deferred items counted correct — reported separately and labelled as such |
| Cascade accuracy (deferred = wrong) | strict lower bound |
| S1 accuracy on accepted | correct among route=S1 / N route=S1 |
| LLM accuracy on escalated | correct among LLM-answered / N LLM-answered |
| S1 accuracy on escalated | what S1 would have scored on the escalated items (shows the value of escalation) |
| ECE | 15 equal-width bins, before and after temperature scaling |
| Top-5 recall | gold ∈ S1 top-5 |
| Invalid LLM output rate | invalid / LLM calls |
| LLM label noise | LLM label ≠ gold, among selected training cases |
| Latency | mean and p95 per item, by route, and end-to-end |
| Cost per 1,000 items | 1000 × mean(est_cost_usd) |
| Cost saving | 1 − cost(cascade) / cost(LLM only) |

## 5. Charts (PNG in `results/<run_id>/plots/`)

| # | Chart | Axes | Purpose |
|---|---|---|---|
| 1 | Risk–coverage curve | x: S1 coverage, y: selective accuracy (raw vs calibrated) | Core selective-prediction result |
| 2 | Accuracy & escalation vs τ | x: τ, y1: cascade accuracy, y2: escalation rate | Justify τ |
| 3 | Reliability diagram | x: confidence bin, y: accuracy, before/after T | Calibration |
| 4 | System comparison | bars: accuracy, cost/1k, mean latency for A–F | Main result slide |
| 5 | Routing distribution per round | stacked bars: % S1 / % LLM / % human, rounds 0–R | Learning loop effect |
| 6 | Learning progression | lines: S1 accuracy, macro-F1, S1 coverage at fixed target accuracy, rounds 0–R; F vs G | H4, H5 |
| 7 | Confusion pairs | top-10 confused intent pairs, S1 vs cascade | Error analysis |

## 6. Result table templates

### Main table
| System | Accuracy (decided) | Macro-F1 | S1 cov. | Esc. rate | Def. rate | Cost / 1k ($) | Mean latency (ms) |
|---|---|---|---|---|---|---|---|
| A TF-IDF | | | 100 % | 0 | 0 | | |
| A' DistilBERT | | | 100 % | 0 | 0 | | |
| B LLM only | | | 0 | 100 % | | | |
| C Random esc. | | | | | | | |
| D Raw cascade | | | | | | | |
| E Calibrated cascade | | | | | | | |
| F Adaptive (round R) | | | | | | | |

### Rounds table
| Round | Train size | Selected (cum.) | LLM label noise | T | τ | S1 acc | S1 cov. | Esc. rate | Cascade acc |
|---|---|---|---|---|---|---|---|---|---|
| 0 | | 0 | – | | | | | | |
| 1..R | | | | | | | | | |

## 7. Threats to validity (put in the report)
- Single dataset, English only, clean short texts.
- LLM labels evaluated against BANKING77 labels, which contain some noise themselves.
- Human reviewer is simulated.
- Local-model latency depends on hardware; cost is an estimate.
- Stream comes from the same distribution as Train (no real drift).
