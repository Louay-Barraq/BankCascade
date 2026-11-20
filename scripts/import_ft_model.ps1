# Import the fine-tuned System 2 GGUF (from notebooks/finetune_s2_kaggle.ipynb) into Ollama (D-016).
# Reuses the chat TEMPLATE of the matching base model already in Ollama, so prompts are formatted
# exactly as in training (Qwen2.5 ChatML). Our requests always send a system message, so the
# base model's default SYSTEM line is never used.
#
# Usage (PowerShell, from the repo root):
#   .\scripts\import_ft_model.ps1 -Gguf "$HOME\Downloads\bankcascade-qwen3b-Q4_K_M.gguf"
#   .\scripts\import_ft_model.ps1 -Gguf ...\bankcascade-qwen7b-Q4_K_M.gguf -Name bankcascade-qwen7b -Base qwen2.5:7b-instruct
#
# If you retrain, give the new model a NEW name (e.g. bankcascade-qwen3b-v2): the LLM cache is
# keyed by the model tag, so reusing a name would mix answers from two different models.
param(
    [Parameter(Mandatory = $true)][string]$Gguf,
    [string]$Name = "bankcascade-qwen3b",
    [string]$Base = "qwen2.5:3b-instruct"
)
# Native tools (ollama) write progress to stderr; check $LASTEXITCODE instead of "Stop".
$ggufPath = (Resolve-Path $Gguf -ErrorAction Stop).Path
$baseModelfile = @(ollama show $Base --modelfile)
if ($LASTEXITCODE -ne 0) { throw "Base model $Base not found: run 'ollama pull $Base' first." }

# Keep the base model's modelfile, but point FROM at our GGUF.
$lines = $baseModelfile -split "`r?`n" | Where-Object { $_ -notmatch '^\s*#' }
$lines = $lines | ForEach-Object { if ($_ -match '^FROM ') { "FROM $ggufPath" } else { $_ } }
$modelfile = Join-Path $env:TEMP "Modelfile.$Name"
[IO.File]::WriteAllLines($modelfile, [string[]]$lines, (New-Object Text.UTF8Encoding($false)))  # no BOM
Write-Host "Modelfile: $modelfile"

ollama create $Name -f $modelfile
if ($LASTEXITCODE -ne 0) { throw "ollama create failed" }
ollama list | Select-String $Name
Write-Host "Done. Evaluate on Calibration with:"
Write-Host "  python -m cascade.cli llm-probe --n 375 --modes candidates --config config/llm_ft.yaml --set llm.concurrency=1 --set llm.model=$Name"
