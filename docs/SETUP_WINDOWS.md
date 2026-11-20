# Setting up the Windows 10 desktop (GTX 1660 Super)

Goal: make the desktop the **fast machine** — the LLM and DistilBERT both run on the GPU — while
continuing exactly where the Mac left off (same splits, same trained model, same 400 cached LLM
answers). Commands are for **PowerShell**. Time: ~30–45 min, mostly downloads.

> Why bother: on the M1 a 7B LLM call took ~6 s (top-5 prompt) to ~11 s (77-label prompt) and one
> DistilBERT training ~13 min. On a GTX 1660 Super both should be several times faster (measure it
> in step 8 — don't assume). The remaining experiments need several thousand LLM calls.

---

## 0. Bring the files that are not in git

`data/` and `artifacts/` are git-ignored. On the Mac they are packed in
**`bankcascade-artifacts.zip`** (257 MB, project root): BANKING77 raw files + splits, the trained
DistilBERT and TF-IDF models, and the LLM cache. Copy it to the desktop (USB stick, Google Drive,
or AirDrop to a phone…). Using it guarantees identical splits and lets every LLM answer already
paid for be reused instead of recomputed.

## 1. Install the prerequisites (once)

Open PowerShell **as your normal user** and run, one by one (each is a `winget` package; accept the prompts):

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id Ollama.Ollama -e
winget install --id OpenJS.NodeJS.LTS -e
```

- **NVIDIA driver**: update to the latest *Studio* or *Game Ready* driver (GeForce Experience or nvidia.com). The PyTorch CUDA 12.8 build needs driver **≥ 570**. Check with `nvidia-smi` (top right shows the driver and max CUDA version).
- **Python 3.12, not 3.14**: on Windows, CUDA builds of PyTorch and every other dependency are reliably available for 3.12. The code supports ≥ 3.11.
- **Node.js** is only for rebuilding the PowerPoint deck.
- **Inter font** (for the deck): download from <https://rsms.me/inter/>, open the zip, select the `extras/ttf/Inter-*.ttf` files → right-click → *Install for all users*.

Close and reopen PowerShell after installing, so `git`, `py`, `ollama`, `node` are on the PATH.

## 2. Windows settings that avoid known problems

```powershell
# allow the venv activation script to run (current user only)
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# git: long paths and LF line endings (the repo has a .gitattributes too)
git config --global core.longpaths true
git config --global core.autocrlf false

# persistent environment variables (take effect in NEW terminals)
setx PYTHONUTF8 1                          # UTF-8 everywhere (τ, é, → in logs and files)
setx HF_HUB_DISABLE_SYMLINKS_WARNING 1     # Hugging Face cache warning on Windows
setx OLLAMA_FLASH_ATTENTION 1              # faster attention, less VRAM
setx OLLAMA_KV_CACHE_TYPE q8_0             # halves KV-cache memory (needs flash attention)
setx OLLAMA_NUM_PARALLEL 2                 # 2 requests at once; matches config/desktop.yaml
setx OLLAMA_KEEP_ALIVE 30m                 # keep the model in VRAM between calls
```

Then **restart Ollama** so it reads the new variables: right-click the llama icon in the system
tray → *Quit Ollama*, then start *Ollama* from the Start menu.

Power: *Settings → System → Power & sleep* → never sleep while plugged in, and choose the
*High performance* power plan (Control Panel → Power Options). Long runs must not be interrupted by sleep.

## 3. Get the code

```powershell
cd $HOME
git clone https://github.com/Louay-Barraq/BankCascade.git
cd BankCascade
```

(Later, to get new commits: `git pull`.)

## 4. Python environment with CUDA PyTorch

The order matters: install the **CUDA build of PyTorch first**, otherwise pip installs the CPU build.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install torch --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements.txt
pip install -e .
```

Check the GPU is visible:

```powershell
python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

Expected: `True NVIDIA GeForce GTX 1660 SUPER`. If `False`: the driver is too old, or the CPU wheel
was installed — run `pip uninstall -y torch` and repeat the `cu128` line.

## 5. Restore data, models and LLM cache

Put `bankcascade-artifacts.zip` in the `BankCascade` folder, then:

```powershell
Expand-Archive .\bankcascade-artifacts.zip -DestinationPath . -Force
dir artifacts\models          # distilbert_..._r0 and tfidf_..._r0
(dir artifacts\llm_cache).Count   # ~400 cached LLM answers
```

## 6. LLM models

```powershell
ollama pull qwen2.5:7b-instruct
ollama pull qwen2.5:3b-instruct
ollama list
```

The cache is keyed by the model **tag**; check that the ID shown for `qwen2.5:7b-instruct` is
**`845dbda0ea48`** (same weights as on the Mac). If it differs, the tag was updated upstream: the
cached answers still load, but new answers come from different weights — note it in `docs/DECISIONS.md`.

Check the model runs fully on the GPU:

```powershell
ollama run qwen2.5:7b-instruct "Bonjour" --verbose
ollama ps
```

`ollama ps` should show **`100% GPU`**. If it shows a CPU/GPU split, the model does not fit in
6 GB with two parallel slots: `setx OLLAMA_NUM_PARALLEL 1`, restart Ollama, and use
`--set llm.concurrency=1`. The `--verbose` output prints *eval rate* (tokens/s) — write it down.

## 7. Check everything works

```powershell
pytest -q                                   # 53 tests
python -m cascade.cli predict "My card still hasn't arrived" --config config/desktop.yaml
python -m cascade.cli llm-probe --n 200 --config config/desktop.yaml
```

The probe must finish in seconds (all 400 answers come from the cache) and print the same numbers
as the Mac run (S1 0.470, LLM top-5 0.470, LLM 77 labels 0.370). That proves the splits, model and
cache transferred correctly. Delete that duplicate results folder afterwards if you like.

## 8. Measure the desktop's speed (2 minutes, worth it)

```powershell
python -m cascade.cli llm-probe --n 220 --config config/desktop.yaml
```

The first 200 items are cached; the last 20 are new and show the real per-call latency in the
progress bar and in `cand_latency_mean_ms` / `full_latency_mean_ms` of the new `metrics.json`.
Multiply by the call counts in the table below to plan the evening.

## 9. Use the GPU well

**Always pass `--config config/desktop.yaml`.** It only changes speed settings (2 parallel LLM
requests, bigger inference batches) — never results.

| Run | What it does | LLM calls (uncached) |
|---|---|---|
| `train-s1 --model distilbert` | retrain S1 (only if the config changes) | 0 |
| `llm-probe` variants | test a fix for the NO-GO (D-011) on 200 Calibration items | ~200–400 each |
| `run-static` | baselines A–E (+ B, B′ unless `eval.run_llm_only=false`) | ~800 (E/D/C), ~6 000 with B/B′ |
| `run-rounds` | 4 rounds of the learning loop | ~3 500 |

- **6 GB is shared.** The 7B model takes ~5 GB of VRAM; DistilBERT training needs ~2–3 GB. `run-rounds` now unloads the LLM automatically before each retraining (it reloads by itself, ~5 s). If you train manually with `train-s1`, first free the GPU: `ollama stop qwen2.5:7b-instruct`.
- **If training ever reports NaN/inf** (fp16 can overflow on GTX 16xx cards): add `--set s1.amp=false`.
- **Long runs**: start them in their own PowerShell window, keep the PC plugged in and awake. Every LLM answer is cached the moment it arrives, so an interrupted run resumes for free when restarted.
- **Watch the GPU**: `nvidia-smi -l 2` in another window (utilisation and memory).

## 10. Working on two machines

- Code, configs, docs and results (`results/`, except big parquet files) go through git: `git pull` before you start, commit and `git push` when you stop.
- `artifacts/` does not: when one machine has produced new models or LLM answers the other needs, zip `artifacts/llm_cache` (and the new `artifacts/models/...` folder) and copy it over, as in step 0. LLM answers are never recomputed if the cache is copied.
- Suggested split: the **desktop** runs everything that calls the LLM or trains; the **Mac** is for the report, the deck and the demo.

## 11. Rebuild the deck on Windows (optional)

```powershell
cd presentation
npm install
node build_deck.js
..\.venv\Scripts\python postprocess.py BankCascade.pptx
start BankCascade.pptx
```

On Windows, PowerPoint can embed Inter in the file (*File → Options → Save → Embed fonts in the
file*), so the deck looks right on any presentation PC.
