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
Status 21 Nov 2026 — static experiment done; learning loop (rounds) not run yet. 1 seed.
Frozen setup (D-017): S1 = DistilBERT (8 epochs), τ for 25 % escalation, System 2 = qwen2.5:7b-instruct zero-shot with prompt v2 (top-5 candidates).

**Static experiment on the official Test set** (3,080 messages; B and B′ on a stratified 770-message subsample) — run `results/20261120-193220_default_run-static`:

| System | Accuracy on decided | Accuracy, deferred = wrong | Sent to LLM | Sent to human | Cost / 1k msgs* | Mean latency |
|---|---|---|---|---|---|---|
| A — TF-IDF | 0.864 | 0.864 | 0 % | 0 % | $0 | 1 ms |
| A′ — DistilBERT alone | **0.913** | **0.913** | 0 % | 0 % | $0 | 75 ms |
| B′ — LLM alone, top-5 candidates | 0.834 | 0.816 | 100 % | 2.2 % | $0.111 | 5.4 s |
| B — LLM alone, all 77 intents | 0.670 | 0.669 | 100 % | 0.1 % | $0.276 | 12.8 s |
| E — calibrated cascade (self-confidence rule) | 0.910 | 0.900 | 25.7 % | 1.1 % | $0.029 | 1.4 s |
| D — raw-confidence cascade | 0.910 | 0.900 | 25.8 % | 1.1 % | $0.029 | 1.4 s |
| E′ — calibrated cascade (agreement rule) | **0.966** | 0.869 | 25.7 % | **10.1 %** | $0.029 | 1.4 s |
| C — random escalation | 0.893 | 0.889 | 25.7 % | 0.5 % | $0.029 | 1.4 s |

\*Estimated as if the LLM were a cheap hosted model; locally it is free but slow.

In short: the small model alone is already strong (91.3 %). Sending its least-confident quarter to the LLM does **not** raise accuracy (0.910), because the LLM is right on only ~68 % of those hard messages. Accepting the LLM only when it **agrees** with the small model gives 96.6 % accuracy on what is decided, at the price of 10 % of messages going to a human. Choosing *which* messages to escalate by confidence clearly beats choosing at random (0.910 vs 0.893), and any cascade is ~90 % cheaper and ~9× faster than using the LLM for everything. Temperature scaling changes nothing for this model (it is already calibrated, T ≈ 0.99).

Model choices, all made on Calibration only (details in `docs/DECISIONS.md`): RoBERTa-base gained +0.3 points over DistilBERT (kept DistilBERT, D-015); prompt v2 raised the LLM from 0.549 to 0.584 on the escalated set (D-014); a QLoRA fine-tuned Qwen2.5-3B did not help (D-016). Zero-shot qwen3.5 / gemma4 / llama3.1 and a fine-tuned 7B are being compared on 21 Nov.

## Team
_Names and roles._
