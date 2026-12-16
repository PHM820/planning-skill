# run-judge.ps1 - build a blind judging folder from two PLAN outputs (A and B). Does NOT call claude.
# Usage:
#   powershell -NoProfile -File run-judge.ps1 -PlanA <file or folder> -PlanB <file or folder> -Task <tasks\T2.md> -TaskId T2 -Out <judge folder> [-Order random|AisX|BisX]
# Round 1: -Order random (default). Round 2 (order flipped): use the opposite of the key written in round 1,
#   e.g. if round 1 key says X=A, run round 2 with -Order BisX.
# Output folder: X.md, Y.md, task.txt, judge-prompt.txt, checklist.md, key.json (keep the key away from the judge).
# The script file is ASCII only (no BOM needed).
param(
  [Parameter(Mandatory = $true)][string]$PlanA,
  [Parameter(Mandatory = $true)][string]$PlanB,
  [Parameter(Mandatory = $true)][string]$Task,
  [Parameter(Mandatory = $true)][ValidatePattern('^T[1-9]$')][string]$TaskId,
  [Parameter(Mandatory = $true)][string]$Out,
  [ValidateSet('random', 'AisX', 'BisX')][string]$Order = 'random'
)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Get-PlanText([string]$path) {
  if (Test-Path $path -PathType Container) {
    $root = (Resolve-Path $path).Path
    $files = Get-ChildItem -Path $root -Recurse -Filter '*.md' | Sort-Object FullName
    $sb = New-Object System.Text.StringBuilder
    foreach ($f in $files) {
      [void]$sb.AppendLine('<!-- file: ' + $f.FullName.Substring($root.Length + 1) + ' -->')
      [void]$sb.AppendLine([System.IO.File]::ReadAllText($f.FullName, $utf8))
      [void]$sb.AppendLine()
    }
    return $sb.ToString()
  }
  return [System.IO.File]::ReadAllText((Resolve-Path $path).Path, $utf8)
}
function Hide-Marks([string]$t) {
  # remove obvious version / tool names so the judge cannot tell which skill version wrote the plan
  $t = [regex]::Replace($t, 'v0\.\d+(\.\d+)?', 'vX')
  $t = $t -replace 'phm-planning', 'planning-skill'
  return $t
}

if ($Order -eq 'random') { $Order = if ((Get-Random -Maximum 2) -eq 0) { 'AisX' } else { 'BisX' } }
$xSrc = if ($Order -eq 'AisX') { $PlanA } else { $PlanB }
$ySrc = if ($Order -eq 'AisX') { $PlanB } else { $PlanA }

New-Item -ItemType Directory -Force -Path $Out | Out-Null
[System.IO.File]::WriteAllText((Join-Path $Out 'X.md'), (Hide-Marks (Get-PlanText $xSrc)), $utf8)
[System.IO.File]::WriteAllText((Join-Path $Out 'Y.md'), (Hide-Marks (Get-PlanText $ySrc)), $utf8)
Copy-Item $Task (Join-Path $Out 'task.txt') -Force
Copy-Item (Join-Path $here 'judge-prompt.txt') (Join-Path $Out 'judge-prompt.txt') -Force

# checklist.md = common axes part of criteria.md + the "### Tn" section of this task
$crit = [System.IO.File]::ReadAllText((Join-Path $here 'criteria.md'), $utf8)
$m = [regex]::Match($crit, "(?ms)^### $TaskId .*?(?=^### T\d|^## |\z)")
if (-not $m.Success) { throw "section $TaskId not found in criteria.md" }
$axes = [regex]::Match($crit, '(?ms)^## .*?(?=^### T1)').Value
[System.IO.File]::WriteAllText((Join-Path $Out 'checklist.md'), ($axes + "`r`n" + $m.Value), $utf8)

$xName = if ($Order -eq 'AisX') { 'A' } else { 'B' }
$yName = if ($Order -eq 'AisX') { 'B' } else { 'A' }
$key = [ordered]@{ order = $Order; X = $xName; Y = $yName; task = $TaskId; planA = $PlanA; planB = $PlanB }
[System.IO.File]::WriteAllText((Join-Path $Out 'key.json'), ($key | ConvertTo-Json), $utf8)
Write-Output ("judge folder ready: {0} (order={1}). Give the judge everything except key.json." -f $Out, $Order)
