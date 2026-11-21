# Zero-shot probe of candidate System 2 models on the 375 escalated Calibration items (D-017 rule:
# a candidate replaces qwen2.5:7b + prompt v2 only if its LLM accuracy is >= 0.614).
# Runs the models one after another in the background (logs\candidates.log) and opens a watcher.
# Thinking models (per `ollama show` capabilities) get llm.think=false.
# Usage (repo root):  .\scripts\probe_candidates.ps1
#                     .\scripts\probe_candidates.ps1 -Models qwen3.5:9b,llama3.1:8b
#                     .\scripts\probe_candidates.ps1 -FtModels bankcascade-qwen7b   # fine-tuned: prompt ft1
param(
    [string[]]$Models = @("qwen3.5:9b", "gemma4:e4b", "llama3.1:8b"),
    [string[]]$FtModels = @()   # fine-tuned System 2 models (config/llm_ft.yaml), probed first
)
$root = Split-Path $PSScriptRoot -Parent
New-Item -ItemType Directory -Force (Join-Path $root "logs") | Out-Null
$log = Join-Path $root "logs\candidates.log"
$py = Join-Path $root ".venv\Scripts\python.exe"

$steps = @()
foreach ($m in $FtModels) {
    ollama show $m *> $null
    if ($LASTEXITCODE -ne 0) { Write-Host "skip $m (not in Ollama)" -ForegroundColor Yellow; continue }
    $tag = ($m -replace "[:.]", "-")
    Write-Host "$m (fine-tuned) -> run_name ft-$tag"
    $steps += "echo ===== $m & `"$py`" -m cascade.cli llm-probe --n 375 --modes candidates --config config/llm_ft.yaml --set llm.concurrency=1 --set llm.timeout_s=120 --set s1.eval_batch_size=512 --set llm.model=$m --set run_name=ft-$tag"
}
foreach ($m in $Models) {
    $info = (ollama show $m 2>$null) -join "`n"
    if ($LASTEXITCODE -ne 0) { Write-Host "skip $m (not pulled)" -ForegroundColor Yellow; continue }
    $caps = if ($info -match "(?s)Capabilities\s*\n(.*?)\n\s*\n") { $Matches[1] } else { "" }  # block ends at blank line
    $think = if ($caps -match "\bthinking\b") { "--set llm.think=false" } else { "" }
    $tag = ($m -replace "[:.]", "-")
    Write-Host "$m -> run_name zs-$tag $think"
    $steps += "echo ===== $m & `"$py`" -m cascade.cli llm-probe --n 375 --modes candidates --config config/desktop.yaml --set llm.concurrency=1 --set llm.timeout_s=120 --set llm.model=$m --set run_name=zs-$tag $think"
}
if (-not $steps) { throw "no models to probe" }
$cmd = "(" + ($steps -join " & ") + " & echo ===== ALL DONE) > `"$log`" 2>&1"
$proc = Start-Process cmd.exe -ArgumentList "/c", "`"$cmd`"" -WorkingDirectory $root -WindowStyle Hidden -PassThru
Write-Host "Started (cmd pid $($proc.Id)); log: $log"
Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "watch_log.ps1"), "-Log", $log, "-JobPid", $proc.Id
