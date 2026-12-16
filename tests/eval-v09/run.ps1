# run.ps1 - run one planning task headlessly with one skill folder.
# Usage:
#   powershell -NoProfile -File run.ps1 -SkillDir <skill folder> -Task <tasks\T1.md> -Out <out folder> [-Model sonnet] [-Mode direct|amplify]
# Notes:
#  - This script calls the paid `claude` CLI. Do not run it until the protocol (README.md) is frozen.
#  - The script file is ASCII only (no BOM needed). Task text is read as UTF-8 and handed to claude through
#    a UTF-8 (no BOM) stdin file, so Korean text is not garbled by the PowerShell 5.1 pipeline encoding.
param(
  [Parameter(Mandatory = $true)][string]$SkillDir,
  [Parameter(Mandatory = $true)][string]$Task,
  [Parameter(Mandatory = $true)][string]$Out,
  [string]$Model = 'sonnet',
  [ValidateSet('direct', 'amplify')][string]$Mode = 'direct',
  [double]$MaxBudgetUsd = 10,
  [int]$TimeoutSec = 3600,
  [switch]$KeepTemp
)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)

if (-not (Test-Path (Join-Path $SkillDir 'SKILL.md'))) { throw "SKILL.md not found in SkillDir: $SkillDir" }
if (-not (Test-Path $Task)) { throw "Task file not found: $Task" }
$claude = Get-Command claude -ErrorAction Stop
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$SkillDir = (Resolve-Path $SkillDir).Path

# 1. empty temp project + git init
$proj = Join-Path ([System.IO.Path]::GetTempPath()) ('eval-v09-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Force -Path $proj | Out-Null
& git -C $proj init -q
$dest = Join-Path $proj '.claude\skills\phm-planning'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item -Path (Join-Path $SkillDir '*') -Destination $dest -Recurse -Force
# A personal (global) skill with the same name wins over a project skill, so the copy gets its own name.
$skillMd = Join-Path $dest 'SKILL.md'
$sk = [System.IO.File]::ReadAllText($skillMd, $utf8) -replace '(?m)^name: phm-planning\s*$', 'name: phm-planning-eval'
[System.IO.File]::WriteAllText($skillMd, $sk, $utf8)
Rename-Item $dest 'phm-planning-eval'

# 2. prompt: slash command + task text (UTF-8, no BOM, via stdin file)
$taskText = [System.IO.File]::ReadAllText((Resolve-Path $Task).Path, $utf8).Trim()
$prompt = "/phm-planning-eval $Mode $taskText"
$stdinFile = Join-Path $Out '_prompt.txt'
[System.IO.File]::WriteAllText($stdinFile, $prompt, $utf8)
$jsonFile = Join-Path $Out 'response.json'
$errFile = Join-Path $Out '_stderr.txt'

# 3. run claude headless (same tool set as the earlier final experiment)
$tools = 'Read,Write,Edit,Glob,Grep,Bash,Agent,WebSearch,WebFetch,Skill'
$argList = @('-p', '--model', $Model, '--output-format', 'json', '--max-budget-usd', "$MaxBudgetUsd",
  '--allowedTools', $tools, '--permission-mode', 'acceptEdits', '--setting-sources', 'project,local')
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$p = Start-Process -FilePath $claude.Source -ArgumentList $argList -WorkingDirectory $proj `
  -RedirectStandardInput $stdinFile -RedirectStandardOutput $jsonFile -RedirectStandardError $errFile `
  -NoNewWindow -PassThru
if (-not $p.WaitForExit($TimeoutSec * 1000)) {
  & taskkill /T /F /PID $p.Id | Out-Null
  Write-Warning "timeout after $TimeoutSec sec; process killed"
}
$sw.Stop()
$exit = $p.ExitCode

# 4. copy results (everything except .claude and .git) and write meta
$planDir = Join-Path $Out 'project'
if (Test-Path $planDir) { Remove-Item -Recurse -Force $planDir }
& robocopy $proj $planDir /E /XD .claude .git /NFL /NDL /NJH /NJS /NP | Out-Null
$global:LASTEXITCODE = 0
$plans = @(Get-ChildItem -Path $planDir -Recurse -Filter 'PLAN.md' -ErrorAction SilentlyContinue)
if ($plans.Count -gt 0) {
  $main = $plans | Sort-Object { $_.FullName.Length } | Select-Object -First 1
  Copy-Item $main.FullName (Join-Path $Out 'PLAN.md') -Force
}

$cost = $null; $turns = $null; $apiMs = $null; $isErr = $null
if (Test-Path $jsonFile) {
  try {
    $j = [System.IO.File]::ReadAllText($jsonFile, $utf8) | ConvertFrom-Json
    if ($j -is [array]) { $j = $j | Where-Object { $_.type -eq 'result' } | Select-Object -Last 1 }
    $cost = $j.total_cost_usd; $turns = $j.num_turns; $apiMs = $j.duration_ms; $isErr = $j.is_error
  } catch { Write-Warning "could not parse response.json: $_" }
}
$planChars = 0
if (Test-Path (Join-Path $Out 'PLAN.md')) { $planChars = ([System.IO.File]::ReadAllText((Join-Path $Out 'PLAN.md'), $utf8)).Length }
$meta = [ordered]@{
  task = (Split-Path $Task -Leaf); skill_dir = $SkillDir; model = $Model; mode = $Mode
  total_cost_usd = $cost; wall_seconds = [math]::Round($sw.Elapsed.TotalSeconds, 1); api_ms = $apiMs
  turns = $turns; is_error = $isErr; exit_code = $exit; plan_found = ($plans.Count -gt 0)
  plan_files = @($plans | ForEach-Object { $_.FullName.Substring($planDir.Length + 1) }); plan_chars = $planChars
  finished_at = (Get-Date).ToString('s')
}
[System.IO.File]::WriteAllText((Join-Path $Out 'meta.json'), ($meta | ConvertTo-Json -Depth 4), $utf8)

# 5. append one row to results.csv next to the output folder
$csv = Join-Path (Split-Path $Out -Parent) 'results.csv'
if (-not (Test-Path $csv)) {
  [System.IO.File]::WriteAllText($csv, "out,task,mode,model,cost_usd,wall_sec,turns,plan_chars,exit,plan_found`r`n", $utf8)
}
$row = '{0},{1},{2},{3},{4},{5},{6},{7},{8},{9}' -f (Split-Path $Out -Leaf), $meta.task, $Mode, $Model, $cost, $meta.wall_seconds, $turns, $planChars, $exit, $meta.plan_found
[System.IO.File]::AppendAllText($csv, $row + "`r`n", $utf8)

if (-not $KeepTemp) { Remove-Item -Recurse -Force $proj -ErrorAction SilentlyContinue }
Write-Output ("done: cost={0} sec={1} plan_found={2} out={3}" -f $cost, $meta.wall_seconds, $meta.plan_found, $Out)
