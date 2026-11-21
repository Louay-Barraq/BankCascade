# banking77-cascade

**A calibrated System 1 / System 2 cascade for banking intent classification.**

A small fast model (DistilBERT) answers when its calibrated confidence is high. Uncertain messages escalate to an LLM that must pick one label from a fixed list. If the LLM is also unsure, the message goes to a (simulated) human reviewer. Selected LLM-labelled hard cases retrain the small model over several rounds, so it handles more traffic alone over time.

```text
message → DistilBERT → temperature scaling → conf ≥ τ ? ── yes → accept
                                               └── no → LLM (top-5 candidates, JSON) → trusted ? ── yes → accept
                                                                                        └── no → human queue
escalated cases → selection → retrain DistilBERT → recalibrate τ → next round
```

## Research question
Can a calibrated cascade match the accuracy of the best single system while sending only a small share of messages to the LLM, and does selective LLM-assisted retraining reduce LLM usage over time?

## Dataset
[BANKING77](https://huggingface.co/datasets/PolyAI/banking77) — 13,083 customer messages, 77 intents, CC BY 4.0.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
ollama pull qwen2.5:7b-instruct

python -m cascade.cli prepare-data --config config/default.yaml
python -m cascade.cli train-s1     --config config/default.yaml --model distilbert
python -m cascade.cli run-static   --config config/default.yaml
python -m cascade.cli run-rounds   --config config/default.yaml
streamlit run app/streamlit_app.py
```

Other commands: `calibrate`, `llm-probe --n 375 --modes candidates` (the escalated Calibration set, with a cascade estimate per trust rule), `export-ft-data` (QLoRA data for System 2), `plots`, `predict "<message>"`.

**Long runs on the Windows desktop** — run in the background with a log and a read-only watcher window (clicking in it cannot pause the job):
```powershell
.\scripts\run_logged.ps1 -Name static run-static --config config/desktop.yaml --set llm.concurrency=1
.\scripts\probe_candidates.ps1                                  # zero-shot probes of candidate LLMs
.\scripts\import_ft_model.ps1 -Gguf <file.gguf> -Name <ollama-name>  # fine-tuned System 2 into Ollama
```

### Working on two machines
Code, configs, docs and small results go through git. Data, models and the LLM cache (`data/`, `artifacts/`) are **not** in git; regenerate them with `prepare-data` / `train-s1`, or copy `artifacts/models/` and `artifacts/llm_cache/` across by hand to skip retraining and LLM calls.

- **Mac (M1)**: Python 3.14 venv, Ollama, training on MPS (`s1.device: auto` picks it).
- **Desktop (GTX 1660 Super, 6 GB, Windows 10)**: follow **[docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md)** step by step (CUDA PyTorch, Ollama GPU settings, restoring `bankcascade-artifacts.zip`). In short, install the CUDA build of PyTorch *before* the rest of the requirements, so `s1.device: auto` picks `cuda`:
  ```bash
  pip install torch --index-url https://download.pytorch.org/whl/cu128
  pip install -r requirements.txt && pip install -e .
  python -c "import torch; print(torch.cuda.is_available())"
  ```

## Documentation
| Doc | Content |
|---|---|
| [docs/PRD.md](docs/PRD.md) | Product requirements, scope, success metrics |
| [docs/TECHNICAL_SPEC.md](docs/TECHNICAL_SPEC.md) | Architecture, modules, interfaces, algorithms |
| [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) | Splits, baselines, metrics, charts |
| [docs/LLM_PROMPT.md](docs/LLM_PROMPT.md) | System 2 prompt and output contract |
| [docs/TASKS.md](docs/TASKS.md) | Backlog by milestone |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Decision log |
| [docs/REPORT_OUTLINE.md](docs/REPORT_OUTLINE.md) | Report and slides outline |
| [docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md) | Windows desktop (GPU) setup and run guide |
| [docs/FINETUNE_KAGGLE.md](docs/FINETUNE_KAGGLE.md) | Fine-tuning the System 2 LLM on Kaggle (QLoRA) |
| [docs/HANDOFF.md](docs/HANDOFF.md) | Project state and next steps for whoever continues |

## Results
Status 21 Nov 2026 — all experiments done (static + learning loop). 1 seed.
Final setup (D-018): S1 = DistilBERT (8 epochs), τ for 25 % escalation (chosen on Calibration), System 2 = **Qwen2.5-7B fine-tuned with QLoRA** on the training messages (`bankcascade-qwen7b`, top-5 candidates), trust rules compared below.

**Static experiment on the official Test set** (3,080 messages) — run `results/20261121-052323_final_run-static`:

| System | Accuracy on decided | Accuracy, deferred = wrong | Sent to human | Cost / 1k msgs* | Mean latency |
|---|---|---|---|---|---|
| A — TF-IDF | 0.864 | 0.864 | 0 % | $0 | 1 ms |
| A′ — DistilBERT alone | 0.913 | 0.913 | 0 % | $0 | 70 ms |
| B′ — fine-tuned LLM alone, top-5 † | 0.923 | 0.901 | 2.3 % | $0.063 | 2.9 s |
| B — zero-shot LLM alone, 77 intents † ‡ | 0.670 | 0.669 | 0.1 % | $0.276 | 12.8 s |
| C — random escalation | 0.911 | 0.908 | 0.3 % | $0.016 | 0.8 s |
| E — calibrated cascade, self-confidence rule | 0.928 | 0.914 | 1.5 % | $0.016 | 0.8 s |
| **E″ — calibrated cascade, fusion rule** | 0.922 | **0.922** | **0 %** | $0.016 | 0.8 s |
| E‴ — fusion + 5 % human budget | 0.944 | 0.906 | 4.1 % | $0.016 | 0.8 s |
| E′ — agreement rule | **0.958** | 0.885 | 7.7 % | $0.016 | 0.8 s |

\*Estimated as if the LLM were a cheap hosted model. † on a stratified 770-message subsample (DistilBERT alone there: 0.904). ‡ zero-shot run of 20 Nov.

In short: DistilBERT alone is already strong (91.3 %). On the quarter of messages it is unsure about, the LLM is right as often as DistilBERT (≈ 70 %) but on *different* messages. Simply believing the LLM (E) therefore gains nothing overall (+0.06 points, not significant). The **fusion rule** — the LLM's choice wins unless DistilBERT is clearly more confident in its own answer — turns that complementarity into **92.2 % with no message sent to a human** (+0.9 points, McNemar p = 0.0015). Sending contested messages to a human raises accuracy on what is automated (94–96 %) at the price of 4–8 % human work. Escalating at random is worse than not escalating (H2), temperature scaling changes nothing for this model (T ≈ 0.99), and every cascade costs ~74 % less than the LLM alone with a quarter of its latency.

All model and rule choices were made on Calibration (`docs/DECISIONS.md`): DistilBERT kept over RoBERTa (D-015); prompt v2 (D-014); System 2 chosen among five LLMs by a rule fixed in advance — the fine-tuned 7B (0.621 on the escalated Calibration messages) beat zero-shot Qwen2.5-7B (0.584), Gemma 4 E4B (0.589) and Llama 3.1 8B (0.555) (D-018); fusion rule found on the Calibration probes (D-018).

**Learning loop** (run `results/20261121-065047_final_run-rounds-llm`): four rounds of LLM-assisted retraining did **not** help — DistilBERT stayed at 91.3 % and its coverage at fixed accuracy at ~83.7 %, because 52–57 % of the selected LLM labels were wrong: the "informative" cases are the LLM–S1 disagreements, where the LLM is right only half the time (D-019).

**Web app:** `python -m cascade.cli serve` → http://127.0.0.1:8000 — animated journey of a message through the cascade, results, a parameter laboratory (τ, trust rule, fusion weight, human budget replayed live) and the method. `--no-live` serves the pre-computed data only (no GPU needed).

## Team
_Names and roles._
