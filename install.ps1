param(
  [ValidateSet("all", "antigravity", "claude", "codex", "agents", "cursor", "workbuddy", "codebuddy", "openclaw", "qclaw")]
  [string]$Target = "all",
  [string]$Project = "",
  [switch]$Link,
  [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$SkillName = "ai-wrapped"
$RepoReal = [IO.Path]::GetFullPath((Resolve-Path -LiteralPath $PSScriptRoot).ProviderPath).TrimEnd('\', '/')
$SkillSrc = [IO.Path]::GetFullPath((Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "skills\$SkillName")).ProviderPath).TrimEnd('\', '/')

if (-not (Test-Path -LiteralPath (Join-Path $SkillSrc "SKILL.md"))) {
  Write-Error "Skill source not found at $SkillSrc"
  exit 1
}

if ($PSBoundParameters.ContainsKey("Project") -and [string]::IsNullOrWhiteSpace($Project)) {
  Write-Error "-Project requires a non-empty path"
  exit 1
}

function Normalize-Path([string]$PathValue) {
  $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PathValue)
  if (Test-Path -LiteralPath $full) {
    $item = Get-Item -LiteralPath $full -Force
    if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      $full = (Resolve-Path -LiteralPath $full).ProviderPath
    }
  } else {
    $parent = Split-Path -Path $full -Parent
    $leaf = Split-Path -Path $full -Leaf
    if ($parent -and (Test-Path -LiteralPath $parent)) {
      $parentReal = (Resolve-Path -LiteralPath $parent).ProviderPath
      $full = Join-Path $parentReal $leaf
    }
  }
  return [IO.Path]::GetFullPath($full).TrimEnd('\', '/')
}

function Test-PathOverlap([string]$A, [string]$B) {
  $aNorm = $A.TrimEnd('\', '/').ToLowerInvariant()
  $bNorm = $B.TrimEnd('\', '/').ToLowerInvariant()
  return ($aNorm -eq $bNorm) -or $aNorm.StartsWith($bNorm + "\") -or $bNorm.StartsWith($aNorm + "\")
}

function Remove-Destination([string]$Dest) {
  if (-not (Test-Path -LiteralPath $Dest)) { return }
  $item = Get-Item -LiteralPath $Dest -Force
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    if ($item.PSIsContainer) {
      [IO.Directory]::Delete($Dest)
    } else {
      [IO.File]::Delete($Dest)
    }
  } else {
    Remove-Item -LiteralPath $Dest -Recurse -Force
  }
}

function Install-One([string]$DestParent) {
  $DestParent = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DestParent)
  $Dest = Join-Path $DestParent $SkillName
  $isReparse = $false
  if (Test-Path -LiteralPath $Dest) {
    $isReparse = [bool]((Get-Item -LiteralPath $Dest -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)
  }
  if (-not $isReparse) {
    $destNorm = Normalize-Path $Dest
    if ((Test-PathOverlap $destNorm $SkillSrc) -or (Test-PathOverlap $destNorm $RepoReal)) {
      Write-Error "Refused (destination overlaps skill source or repo): $Dest"
      exit 1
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
  if (-not $isReparse) {
    $destNorm = Normalize-Path $Dest
    if ((Test-PathOverlap $destNorm $SkillSrc) -or (Test-PathOverlap $destNorm $RepoReal)) {
      Write-Error "Refused (destination overlaps skill source or repo): $Dest"
      exit 1
    }
  }
  $Id = [Guid]::NewGuid().ToString("N")
  $Stage = Join-Path $DestParent ".$SkillName.stage.$Id"
  $Backup = Join-Path $DestParent ".$SkillName.bak.$Id"
  $linked = $false
  $backedUp = $false
  try {
    if ($Link) {
      if (Test-Path -LiteralPath $Dest) {
        [IO.Directory]::Move($Dest, $Backup)
        $backedUp = $true
      }
      try {
        New-Item -ItemType Junction -Path $Stage -Target $SkillSrc | Out-Null
        $linked = $true
      } catch {
        Write-Warning "Junction creation failed; falling back to copy: $_"
        Remove-Destination $Stage
      }
    }
    if (-not $linked) {
      Copy-Item -LiteralPath $SkillSrc -Destination $Stage -Recurse -Force
      # Windows PowerShell 5.1 ignores -Include with -LiteralPath. Enumerate before deleting.
      @(Get-ChildItem -LiteralPath $Stage -Recurse -Force) |
        Where-Object { ($_.PSIsContainer -and $_.Name -eq "__pycache__") -or (-not $_.PSIsContainer -and $_.Extension -eq ".pyc") } |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    }
    foreach ($required in @("SKILL.md", "scripts\collect_chats.py", "scripts\render_wrapped.py")) {
      if (-not (Test-Path -LiteralPath (Join-Path $Stage $required) -PathType Leaf)) {
        throw "Staged skill missing $required for $Dest"
      }
    }
    if (-not $backedUp -and (Test-Path -LiteralPath $Dest)) {
      [IO.Directory]::Move($Dest, $Backup)
      $backedUp = $true
    }
    [IO.Directory]::Move($Stage, $Dest)
  } catch {
    if ($backedUp) {
      try { [IO.Directory]::Move($Backup, $Dest) }
      catch { throw "Restore failed. Previous installation retained at $Backup. $_" }
    }
    throw
  } finally {
    Remove-Destination $Stage
  }
  if ($backedUp) { Remove-Destination $Backup }
  if ($linked) { Write-Host "Linked: $Dest -> $SkillSrc" }
  else { Write-Host "Installed: $Dest" }
}

if ($PSBoundParameters.ContainsKey("Project")) {
  Install-One (Join-Path $Project ".agents\skills")
  if ($Uninstall) { Write-Host "Uninstall complete." }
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
    foreach ($opt in @(".gemini", ".config\opencode", ".kimi", ".cursor", ".workbuddy-ai", ".workbuddy", ".codebuddy", ".openclaw", ".qclaw")) {
      if (Test-Path -LiteralPath (Join-Path $HomeDir $opt) -PathType Container) {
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
if ($Uninstall) {
  Write-Host "Uninstall complete."
} else {
  Write-Host "Done! Open your AI assistant and say: 'Generate my monthly AI Wrapped year-in-review'."
}
