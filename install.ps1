<#
.SYNOPSIS
  Install skills from this repository for Claude Code, Antigravity and other agents.
.EXAMPLE
  .\install.ps1
  .\install.ps1 testimonial-video-engine
  .\install.ps1 -Workspace "C:\Users\you\my-project"
#>
param(
  [Parameter(Position = 0, ValueFromRemainingArguments = $true)][string[]]$Skills,
  [string]$Workspace = ""
)

$ErrorActionPreference = "Stop"
$Root = Join-Path $PSScriptRoot "skills"
if (-not $Skills) {
  $Skills = Get-ChildItem $Root -Directory | Where-Object { Test-Path (Join-Path $_.FullName "SKILL.md") } | ForEach-Object Name
}
$Targets = if ($Workspace) {
  ".claude\skills", ".agents\skills" | ForEach-Object { Join-Path $Workspace $_ }
} else {
  ".claude\skills", ".gemini\config\skills", ".agents\skills" | ForEach-Object { Join-Path $HOME $_ }
}

foreach ($Skill in $Skills) {
  $Src = Join-Path $Root $Skill
  if (-not (Test-Path (Join-Path $Src "SKILL.md"))) { throw "No skill named '$Skill'" }
  foreach ($Target in $Targets) {
    $Dest = Join-Path $Target $Skill
    if (Test-Path $Dest) {
      # Replace earlier copies of the same skill; never delete anything else
      $Md = Join-Path $Dest "SKILL.md"
      if (-not ((Test-Path $Md) -and (Select-String -Path $Md -Pattern "^name: $Skill$" -Quiet))) {
        throw "$Dest exists and is not this skill. Move it away and run again."
      }
      Remove-Item -Recurse -Force $Dest
    }
    New-Item -ItemType Directory -Force -Path $Target | Out-Null
    Copy-Item -Recurse $Src $Dest
    Write-Host "[OK] $Dest"
  }
}
