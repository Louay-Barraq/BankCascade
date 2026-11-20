# Escalated-set probe on Calibration (375 items = the 25 % the cascade escalates; D-014),
# candidates mode, desktop settings. Comparable across prompts / models.
# Usage (repo root):
#   .\scripts\probe.ps1 -Config config/prompt_v2.yaml -Model qwen2.5:3b-instruct -RunName v2-3b-zeroshot
param(
    [string]$Config = "config/prompt_v2.yaml",
    [string]$Model = "",
    [string]$RunName = "",
    [int]$N = 375
)
$extra = @()
if ($Model) { $extra += @("--set", "llm.model=$Model") }
if ($RunName) { $extra += @("--set", "run_name=$RunName") }
& "$PSScriptRoot\..\.venv\Scripts\python.exe" -m cascade.cli llm-probe --n $N --modes candidates `
    --config $Config --set llm.concurrency=1 --set llm.timeout_s=120 --set s1.eval_batch_size=512 @extra
