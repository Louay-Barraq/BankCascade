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

## Results
_To be filled on day 6–7 (≈ 24–25 Nov 2026)._

## Team
_Names and roles._
