# Goal — improve BankCascade as far as the evidence allows (night of 21 Nov 2026)

Written at 04:45 on 21 Nov while the team sleeps (~8 h of free desktop). Status log at the bottom.

## Objective
Make the cascade **beat the small model alone** on the official Test set, at **low LLM and human
cost**, with every choice made on Calibration only — and finish the experiments the report needs.

## Measurable targets (Test, 1 seed; all thresholds/rules fixed on Calibration)
| # | Target | Now (run-static 20 Nov) |
|---|---|---|
| T1 | Cascade accuracy, deferred = wrong, **> A′ (0.913)** with ≤ 30 % escalated and ≤ 5 % deferred (H1) | E 0.900 ✗ |
| T2 | A trust rule that keeps **≥ 0.95** accuracy on decided messages with **≤ 5 %** deferred | E′ 0.966 but 10.1 % deferred ✗ |
| T3 | Learning loop: S1 coverage at fixed accuracy **rises** over rounds and LLM calls **fall** (H4) | not run |
| T4 | Mean latency of an escalated message **≤ 3 s** on the desktop | 5.4 s ✗ |

## Levers, in order (cheapest evidence first)
1. **System 2 choice** — the fine-tuned 7B passes the pre-set rule (0.621 ≥ 0.614 on the escalated set; 2.9 s/msg). Finish the candidate probes (gemma4:e4b, llama3.1:8b; qwen3.5:9b too slow on 6 GB) and pick the best by the rule (D-018).
2. **Trust rule that targets a deferral budget** — generalise the agreement rule: accept the LLM's label when S1's calibrated probability *for that label* is ≥ θ, with θ chosen on Calibration for ≤ 5 % deferral. Evaluated offline on the probe CSVs first (no LLM calls); adopted only if it beats both existing rules on Calibration.
3. **Rerun `run-static`** with the chosen System 2 (+ the new rule as E″ if adopted).
4. **`run-rounds`** (learning loop) with the frozen setup → rounds table, charts 5–6.
5. In parallel (no GPU): presentation Morph patterns from the Analyse Numérique deck; the web app (message-journey visualisation, statistics, parameter playground).

## Guardrails
Golden rules of `CLAUDE.md` (no leakage, nothing tuned on Test, deferred ≠ correct, cached LLM calls, config-driven). Every decision recorded in `DECISIONS.md`. No Co-Authored-By trailers; push in small batches.

## Status log
- 04:45 — FT 7B probe done (0.621, passes). qwen3.5:9b probe died at 47/375 (15 s/msg, mostly CPU — impractical). gemma4:e4b running, llama3.1:8b queued.
- 05:00 — **Fusion trust rule** (D-018) found offline on the Calibration probes: escalated messages keep S1's label unless the LLM's choice + 0.5 beats S1's own confidence. Calibration: 0.905 vs S1 alone 0.894 with **0 %** deferred (T1 ✓ on Calibration); 0.929–0.932 on decided with a 5 % human budget (T2 ✓ on Calibration). With fusion, the choice of LLM barely matters (0.904–0.907 for 7B v2 / FT 7B / gemma4). Implemented (`trust_rule: fusion`, tests), run-static reports E″ and E‴.
- 05:00 — gemma4:e4b probe: 0.589 (< 0.614, fails the rule; 2.6 s/msg).
- 05:00 — **Web app** built (`app/web`, `python -m cascade.cli serve`): animated message journey, results, parameter laboratory (exact replay on the 770 B′ messages), method. Verified in the browser.
- 05:05 — **Deck**: carousel (state of the art), camera-zoom "Suivons un message" (3 slides), section dividers with the route nodes as fixed anchor, progressive results build; notes re-timed to ~10:24. PowerPoint automation cannot open files in this session → layout checked with a python-pptx renderer; final visual check in PowerPoint still to do.
- 05:22 — llama3.1:8b probe 0.555 (fails). **System 2 = fine-tuned Qwen2.5-7B** (0.621, the only candidate passing the pre-set rule) — D-018. Final run-static + run-rounds started (`scripts/run_final.ps1`, `logs/final.log`).
- 06:50 — **Final run-static (Test)**: A′ 0.913 · E 0.914 (n.s., p = 0.94) · **E″ fusion 0.922 with 0 % deferred (+0.9, McNemar p = 0.0015) → T1 ✓** · E‴ 0.944 on decided at 4.1 % deferred (**T2 ~**: 0.95 with ≤ 5 % not quite reached — 0.944 at 4.1 %; agreement reaches 0.958 at 7.7 %) · C 0.908 · cost $0.016/1k (−74 % vs LLM alone) · mean latency 0.8 s; LLM latency 2.9 s (**T4 ✓**). Web data + deck rebuilt from it; report §6.1–6.3, §7, §8.1, conclusion (2 of 3 points), Appendix A written; README updated.
- 06:55 — run-rounds (T3) in progress.
- 07:56 — Round 1 of the loop: 52 cases selected, **LLM label noise 52 %**; S1 accuracy 0.913 → 0.911, S1 coverage at target accuracy 0.838 → 0.806 (worse); cascade accuracy on decided 0.928 → 0.932. Diagnosis (buffer, gold used for analysis only): 46/52 selected cases are LLM–S1 disagreements, where the LLM is right only 48 %; agreeing cases are right 81 % but excluded as "uninformative". Informative ≠ reliable: the loop as specified feeds S1 coin-flip labels. H4 likely fails; run left unchanged (protocol). Future work: route disagreements to humans and learn from their labels.
- 11:05 — Learning loop finished (D-019): H4 not supported (S1 0.9133 → 0.9133, coverage at target 0.838 → 0.836, cascade strict 0.914 → 0.905; label noise 52–57 %). Report §6.4 + conclusion written; deck rounds slide states the honest result; web app verified **live** with the fine-tuned LLM.

## Scorecard (end of night)
| Target | Result |
|---|---|
| T1 cascade > A′ with ≤ 30 % escalated, ≤ 5 % deferred | ✓ **fusion E″ 0.922 vs 0.913, 0 % deferred, p = 0.0015** (pre-specified E: 0.914, n.s.) |
| T2 ≥ 0.95 on decided with ≤ 5 % deferred | ~ 0.944 at 4.1 % (fusion + budget); 0.958 needs 7.7 % (agreement) |
| T3 loop raises S1 coverage, lowers LLM calls | ✗ no gain; diagnosis: informative cases are the ones the LLM mislabels (52–57 % noise) |
| T4 escalated-message latency ≤ 3 s | ✓ 2.9 s (fine-tuned 7B, no few-shot examples) |
