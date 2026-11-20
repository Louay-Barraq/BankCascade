# Fine-tuning the System 2 LLM on Kaggle (D-016)

Goal: a **QLoRA fine-tuned Qwen2.5-3B-Instruct** that picks the intent among S1's top-5 better
than the zero-shot 7B, small enough to run **fully on the 6 GB GPU** (≈ 4× faster than the 7B).
Training uses the **Train split only**; Calibration/Test never leave the desktop.
Total: ~15 min of clicks + ~1 h of Kaggle GPU time.

Why Kaggle: free (~30 GPU-hours/week, T4 16 GB), works outside the US, no card. The GitHub
Student Pack has no Colab offer and the free Colab Pro for students is closed.

## 1. One-time Kaggle setup (you)

1. Create an account at <https://www.kaggle.com> (Google sign-in is fine).
2. **Verify your phone number**: *Settings → Phone verification*. Without it, notebooks get
   no GPU and no internet.

## 2. Make the training data (desktop, already done once)

```powershell
python -m cascade.cli export-ft-data --config config/llm_ft.yaml
```

This writes `artifacts\finetune\train.jsonl` (5,400 chats), `val.jsonl` (601) and `summary.json`.
Each chat is exactly what System 2 sends at inference (system prompt + candidate prompt with
the v2 descriptions, no examples) followed by the target JSON answer. Candidates = gold + the 4
labels S1 finds most similar (hard negatives); ~10 % of chats leave the gold out and teach
`none_of_these`.

## 3. Upload the data as a private Kaggle dataset (you)

*Kaggle → Create → New Dataset* → drag `train.jsonl` and `val.jsonl` from
`C:\Users\Ellou\develop\BankCascade\artifacts\finetune\` → title `bankcascade-ft` →
visibility **Private** → *Create*.

## 4. Run the notebook (you)

1. *Kaggle → Create → New Notebook → File → Import Notebook* → upload
   `notebooks\finetune_s2_kaggle.ipynb`.
2. Right panel: *Session options* → **Accelerator: GPU T4 x2** (P100 also works) →
   **Internet: on**.
3. *Add Input* (right panel) → *Your Datasets* → `bankcascade-ft`.
4. *Run All*. Watch the training loss fall (from ~1–2 to well under 0.2). The sanity cell prints
   `val accuracy` (on part of Train — only a smoke test; expect clearly above 0.8) and
   `valid JSON` (should be 1.000).
5. When the last cell finishes, open *Output* (right panel, `/kaggle/working`) and download
   **`bankcascade-qwen3b-Q4_K_M.gguf`** (~1.9 GB).

Tip: *Save Version → Save & Run All (Commit)* runs it in the background, so you can close the
tab; the GGUF then appears under the version's *Output* tab.

If a cell fails on package versions (Unsloth moves fast), restart the session and *Run All*
again; if it persists, send me the error text.

## 5. Import into Ollama and evaluate (desktop)

```powershell
.\scripts\import_ft_model.ps1 -Gguf "$HOME\Downloads\bankcascade-qwen3b-Q4_K_M.gguf"
```
```powershell
python -m cascade.cli llm-probe --n 375 --modes candidates --config config/llm_ft.yaml --set llm.concurrency=1
```

The probe runs on the 375 Calibration messages the cascade escalates and prints, per trust
rule, the cascade's accuracy on decided messages, coverage and deferral — directly comparable
with the v1 and v2 runs (D-014). Only Calibration is used to decide (golden rule 2).

**Retraining?** Give the new model a new name (`-Name bankcascade-qwen3b-v2` and
`--set llm.model=...`): LLM answers are cached by model tag.

**7B instead of 3B:** in the notebook set `BASE_MODEL = "unsloth/Qwen2.5-7B-Instruct"` and
`OUT_NAME = "bankcascade-qwen7b"` (training ~2× longer), then
`.\scripts\import_ft_model.ps1 -Gguf ...\bankcascade-qwen7b-Q4_K_M.gguf -Name bankcascade-qwen7b -Base qwen2.5:7b-instruct`.
