<#
.SYNOPSIS
  Install the video-growth-engine skill into Antigravity (~/.gemini/config/skills)
  and cross-agent (~/.agents/skills) directories on Windows PowerShell.
.EXAMPLE
  .\install.ps1
  .\install.ps1 -Workspace "C:\Users\you\my-project"
#>
param(
  [string]$Workspace = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillSrc = Join-Path $ScriptDir "skill\video-growth-engine"

function Install-Target([string]$Dest) {
  $Parent = Split-Path -Parent $Dest
  if (-not (Test-Path $Parent)) {
    New-Item -ItemType Directory -Force -Path $Parent | Out-Null
  }
  if (Test-Path $Dest) {
    Remove-Item -Recurse -Force $Dest
  }
  Copy-Item -Recurse -Force $SkillSrc $Dest
  Write-Host "[OK] Installed skill to: $Dest"
}

if ($Workspace -ne "") {
  Install-Target (Join-Path $Workspace ".agents\skills\video-growth-engine")
} else {
  Install-Target (Join-Path $HOME ".gemini\config\skills\video-growth-engine")
  Install-Target (Join-Path $HOME ".agents\skills\video-growth-engine")
}

Write-Host "Done. Copy skill\video-growth-engine\templates\config.example.json to your project as config.json to get started."
