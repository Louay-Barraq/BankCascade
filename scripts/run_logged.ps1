# Run a long cascade CLI command in the background, logged to logs\<Name>.log, and open a watcher
# window. The job itself has no console, so clicking in the watcher (QuickEdit) can't pause it;
# closing the watcher doesn't stop it either. Stop the job with: Stop-Process -Id <pid shown>.
# Usage (repo root):
#   .\scripts\run_logged.ps1 -Name static run-static --config config/desktop.yaml --set llm.concurrency=1
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$CliArgs
)
$root = Split-Path $PSScriptRoot -Parent
New-Item -ItemType Directory -Force (Join-Path $root "logs") | Out-Null
$log = Join-Path $root "logs\$Name.log"
$py = Join-Path $root ".venv\Scripts\python.exe"
$argLine = ($CliArgs | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -join " "
$cmd = "`"$py`" -m cascade.cli $argLine > `"$log`" 2>&1"
$proc = Start-Process cmd.exe -ArgumentList "/c", "`"$cmd`"" -WorkingDirectory $root -WindowStyle Hidden -PassThru
Write-Host "Started '$Name' (cmd pid $($proc.Id)); log: $log"
Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "watch_log.ps1"), "-Log", $log, "-JobPid", $proc.Id
