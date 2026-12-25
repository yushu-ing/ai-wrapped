param(
  [ValidateSet("all", "antigravity", "claude", "codex", "agents", "cursor", "workbuddy", "codebuddy", "openclaw", "qclaw")]
  [string]$Target = "all",
  [string]$Project = "",
  [switch]$Link,
  [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$SkillName = "ai-wrapped"
$SkillSrc = (Resolve-Path (Join-Path $PSScriptRoot "skills\$SkillName")).Path

if (-not (Test-Path (Join-Path $SkillSrc "SKILL.md"))) {
  Write-Error "Skill source not found at $SkillSrc"
  exit 1
}

function Remove-Destination([string]$Dest) {
  if (-not (Test-Path -LiteralPath $Dest)) { return }
  $item = Get-Item -LiteralPath $Dest -Force
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    [IO.Directory]::Delete($Dest)
  } else {
    Remove-Item -LiteralPath $Dest -Recurse -Force
  }
}

function Install-One([string]$DestParent) {
  $Dest = Join-Path $DestParent $SkillName
  if (Test-Path -LiteralPath $Dest) {
    $resolved = (Resolve-Path -LiteralPath $Dest).Path
    if ($resolved -eq $SkillSrc -and -not ((Get-Item -LiteralPath $Dest -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      Write-Host "Skipped (destination is skill source): $Dest"
      return
    }
  }
  if ($Uninstall) {
    if (Test-Path -LiteralPath $Dest) {
      Remove-Destination $Dest
      Write-Host "Removed: $Dest"
    } else {
      Write-Host "Not installed: $Dest"
    }
    return
  }
  New-Item -ItemType Directory -Force -Path $DestParent | Out-Null
  Remove-Destination $Dest
  if ($Link) {
    try {
      New-Item -ItemType Junction -Path $Dest -Target $SkillSrc | Out-Null
      Write-Host "Linked: $Dest -> $SkillSrc"
      return
    } catch {
      Write-Warning "Junction creation failed; falling back to copy: $_"
    }
  }
  Copy-Item -Recurse -Force $SkillSrc $Dest
  Get-ChildItem -Path $Dest -Recurse -Force -Include "__pycache__","*.pyc" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
  Write-Host "Installed: $Dest"
}

if ($Project -ne "") {
  Install-One (Join-Path $Project ".agents\skills")
  exit 0
}

$HomeDir = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
$Dirs = @()
switch ($Target) {
  "all" {
    $Dirs += (Join-Path $HomeDir ".gemini\config\skills")
    $Dirs += (Join-Path $HomeDir ".claude\skills")
    $Dirs += (Join-Path $HomeDir ".codex\skills")
    $Dirs += (Join-Path $HomeDir ".agents\skills")
    foreach ($opt in @(".cursor", ".workbuddy-ai", ".workbuddy", ".codebuddy", ".openclaw", ".qclaw")) {
      if (Test-Path (Join-Path $HomeDir $opt)) {
        $Dirs += (Join-Path $HomeDir "$opt\skills")
      }
    }
  }
  "antigravity" { $Dirs += (Join-Path $HomeDir ".gemini\config\skills") }
  "claude"      { $Dirs += (Join-Path $HomeDir ".claude\skills") }
  "codex"       { $Dirs += (Join-Path $HomeDir ".codex\skills") }
  "agents"      { $Dirs += (Join-Path $HomeDir ".agents\skills") }
  "cursor"      { $Dirs += (Join-Path $HomeDir ".cursor\skills") }
  "workbuddy"   { $Dirs += (Join-Path $HomeDir ".workbuddy-ai\skills"); $Dirs += (Join-Path $HomeDir ".workbuddy\skills") }
  "codebuddy"   { $Dirs += (Join-Path $HomeDir ".codebuddy\skills") }
  "openclaw"    { $Dirs += (Join-Path $HomeDir ".openclaw\skills") }
  "qclaw"       { $Dirs += (Join-Path $HomeDir ".qclaw\skills") }
}

foreach ($d in $Dirs) { Install-One $d }
Write-Host ""
Write-Host "Done! Open your AI assistant and say: 'Generate my monthly AI Wrapped year-in-review'."
