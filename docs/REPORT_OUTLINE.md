# Report & Presentation Outline

## Report (≈ 15–20 pages)

1. **Introduction** — cost/latency problem of LLMs in customer support; research question; contributions (calibrated cascade, human path, selective LLM-assisted retraining, full evaluation).
2. **Related work**
   - Selective prediction: Geifman & El-Yaniv (2017).
   - Learning to defer: Madras et al. (2018); Mozannar & Sontag (2020); Verma & Nalisnick (2022).
   - Calibration: Guo et al. (2017), *On Calibration of Modern Neural Networks* (temperature scaling).
   - LLM cascades & routing: FrugalGPT (Chen et al., 2023); RouteLLM (Ong et al., 2024).
   - Intent detection on BANKING77: Casanueva et al. (2020).
   - Active learning (survey: Settles, 2009).
3. **Dataset** — BANKING77, splits, class balance, examples of confusable intents.
4. **Method** — architecture diagram; System 1; uncertainty features & temperature scaling; routing & τ selection; System 2 prompt & validation; trust rule & human path; learning loop & selection rule.
5. **Experimental setup** — systems A–G, metrics, hardware, LLM model, cost assumptions.
6. **Results**
   - 6.1 System 1 & calibration (reliability diagram, ECE)
   - 6.2 Static cascade vs baselines (main table, risk–coverage, system comparison chart)
   - 6.3 Learning loop (rounds table, routing distribution, learning progression, F vs G)
   - 6.4 Ablations
7. **Error analysis** — confused pairs; cases the LLM fixed; cases the LLM got wrong; deferred cases.
8. **Discussion** — when the cascade helps, limitations, threats to validity (EXPERIMENTS §7), ethics (no high-stakes use without human review).
9. **Conclusion & future work** — learned router, real drift, multilingual / Tunisian dialect extension (TSAC), production concerns.
10. **References** and **Appendix** (prompt, configs, extra charts).

## Slides (≈ 12–15 slides, 15 min)

1. Title + team
2. Problem: small model fast but overconfident vs LLM accurate but costly
3. Research question
4. Architecture diagram (one slide, animated build if possible)
5. Dataset & a pair of confusable examples
6. Calibration: reliability diagram before/after
7. Routing: risk–coverage curve + chosen τ
8. Main results table / system comparison chart
9. Learning loop: routing distribution per round
10. Learning progression (F vs G)
11. Error analysis: one LLM rescue, one LLM mistake, one deferral
12. Live demo (Streamlit)
13. Limitations & honest takeaways
14. Conclusion & future work
15. Questions
