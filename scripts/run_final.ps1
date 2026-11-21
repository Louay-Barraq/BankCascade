# Final experiments with the frozen setup (config/final.yaml, D-018): run-static, then run-rounds,
# then re-export the web app data. Runs in the background (logs\final.log) with a watcher window.
# Usage (repo root):  .\scripts\run_final.ps1
$root = Split-Path $PSScriptRoot -Parent
New-Item -ItemType Directory -Force (Join-Path $root "logs") | Out-Null
$log = Join-Path $root "logs\final.log"
$py = Join-Path $root ".venv\Scripts\python.exe"
foreach ($m in @("qwen2.5:7b-instruct", "qwen2.5:3b-instruct", "bankcascade-qwen3b", "gemma4:e4b", "llama3.1:8b", "qwen3.5:9b")) { ollama stop $m *> $null }
$cli = "`"$py`" -m cascade.cli"
$steps = @(
    "echo ===== run-static & $cli run-static --config config/final.yaml",
    "echo ===== run-rounds & $cli run-rounds --config config/final.yaml",
    "echo ===== export-web-data & $cli export-web-data --config config/final.yaml",
    "echo ===== ALL DONE"
)
$cmd = "(" + ($steps -join " & ") + ") > `"$log`" 2>&1"
$proc = Start-Process cmd.exe -ArgumentList "/c", "`"$cmd`"" -WorkingDirectory $root -WindowStyle Hidden -PassThru
Write-Host "Started final runs (cmd pid $($proc.Id)); log: $log"
Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "watch_log.ps1"), "-Log", $log, "-JobPid", $proc.Id
