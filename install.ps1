param(
  [ValidateSet("all", "antigravity", "claude", "codex", "agents", "cursor")]
  [string]$Target = "all",
  [string]$Project = "",
  [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$SkillName = "ai-wrapped"
$SkillSrc = Join-Path $PSScriptRoot "skills\$SkillName"

if (-not (Test-Path (Join-Path $SkillSrc "SKILL.md"))) {
  Write-Error "Skill source not found at $SkillSrc"
  exit 1
}

function Install-One([string]$DestParent) {
  $Dest = Join-Path $DestParent $SkillName
  if ($Uninstall) {
    if (Test-Path $Dest) {
      Remove-Item -Recurse -Force $Dest
      Write-Host "Removed: $Dest"
    } else {
      Write-Host "Not installed: $Dest"
    }
    return
  }
  New-Item -ItemType Directory -Force -Path $DestParent | Out-Null
  if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
  Copy-Item -Recurse -Force $SkillSrc $Dest
  Write-Host "Installed: $Dest"
}

if ($Project -ne "") {
  Install-One (Join-Path $Project ".agents\skills")
  exit 0
}

$HomeDir = $env:USERPROFILE
$Dirs = @()
switch ($Target) {
  "all" {
    $Dirs += (Join-Path $HomeDir ".gemini\config\skills")
    $Dirs += (Join-Path $HomeDir ".claude\skills")
    $Dirs += (Join-Path $HomeDir ".codex\skills")
    $Dirs += (Join-Path $HomeDir ".agents\skills")
    if (Test-Path (Join-Path $HomeDir ".cursor")) {
      $Dirs += (Join-Path $HomeDir ".cursor\skills")
    }
  }
  "antigravity" { $Dirs += (Join-Path $HomeDir ".gemini\config\skills") }
  "claude"      { $Dirs += (Join-Path $HomeDir ".claude\skills") }
  "codex"       { $Dirs += (Join-Path $HomeDir ".codex\skills") }
  "agents"      { $Dirs += (Join-Path $HomeDir ".agents\skills") }
  "cursor"      { $Dirs += (Join-Path $HomeDir ".cursor\skills") }
}

foreach ($d in $Dirs) { Install-One $d }
Write-Host ""
Write-Host "Done! Open your AI assistant and say: 'Generate my monthly AI Wrapped year-in-review'."
