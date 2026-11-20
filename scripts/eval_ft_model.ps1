# Import the fine-tuned System 2 GGUF into Ollama and run the escalated-set probe on Calibration
# (375 items = the 25 % the cascade escalates), so it is comparable with prompt v1/v2 (D-014).
# Usage (repo root):  .\scripts\eval_ft_model.ps1
#                     .\scripts\eval_ft_model.ps1 -Gguf artifacts\models\llm\other.gguf -Name bankcascade-qwen3b-v2
param(
    [string]$Gguf = "artifacts\models\llm\bankcascade-qwen3b-Q4_K_M.gguf",
    [string]$Name = "bankcascade-qwen3b",
    [string]$Base = "qwen2.5:3b-instruct"
)
Write-Host "== 1/2 Importing $Gguf into Ollama as $Name" -ForegroundColor Cyan
& "$PSScriptRoot\import_ft_model.ps1" -Gguf $Gguf -Name $Name -Base $Base
if ($LASTEXITCODE -ne 0) { throw "import failed" }

Write-Host "== 2/2 Probe on the 375 escalated Calibration items (candidates mode)" -ForegroundColor Cyan
& "$PSScriptRoot\..\.venv\Scripts\python.exe" -m cascade.cli llm-probe --n 375 --modes candidates `
    --config config/llm_ft.yaml --set llm.concurrency=1 --set llm.timeout_s=120 `
    --set s1.eval_batch_size=512 --set "llm.model=$Name"
Write-Host "== Done" -ForegroundColor Cyan
