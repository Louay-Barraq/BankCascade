# Follow a cascade log: prints new log lines and the latest progress-bar state (tqdm uses \r,
# which Get-Content -Wait would not show). Read-only: safe to click in, close or Ctrl-C.
param(
    [Parameter(Mandatory = $true)][string]$Log,
    [int]$JobPid = 0,
    [int]$EverySeconds = 5
)
$host.UI.RawUI.WindowTitle = "watch: " + (Split-Path $Log -Leaf)
$seen = 0
$lastBar = ""
while ($true) {
    if (Test-Path $Log) {
        $text = [IO.File]::ReadAllText($Log)   # the writer keeps the file open; ReadAllText still works
        $parts = $text -split "`r`n|`n"
        $done = $parts.Count - 1                 # last part may be an unfinished line
        for ($i = $seen; $i -lt $done; $i++) {
            $line = ($parts[$i] -split "`r")[-1]
            if ($line.Trim()) { Write-Host $line }
        }
        $seen = [Math]::Max($seen, $done)
        $bar = ($parts[-1] -split "`r" | Where-Object { $_.Trim() })[-1]
        if ($bar -and $bar -ne $lastBar) { Write-Host ("  " + $bar.Trim()) -ForegroundColor DarkCyan; $lastBar = $bar }
    }
    if ($JobPid -and -not (Get-Process -Id $JobPid -ErrorAction SilentlyContinue)) {
        Write-Host "== job finished ==" -ForegroundColor Green
        break
    }
    Start-Sleep -Seconds $EverySeconds
}
