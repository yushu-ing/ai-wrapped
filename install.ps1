<#
.SYNOPSIS
  Install, link, or uninstall the ai-wrapped skill on Windows (PowerShell 5.1 & 7).

.DESCRIPTION
  Installs the ai-wrapped skill into one or more AI client skill directories
  (Antigravity, Claude Code, Codex, universal ~/.agents, and detected optional clients),
  or into a single project directory (<Project>\.agents\skills\ai-wrapped).

  Tip: If script execution is restricted, run with:
    powershell -ExecutionPolicy Bypass -File .\install.ps1 -Target all

.PARAMETER Target
  Target AI client(s): all, antigravity, claude, codex, agents, gemini, opencode,
  kimi, cursor, workbuddy, codebuddy, openclaw, qclaw. Default: all.

.PARAMETER Project
  Install into <Project>\.agents\skills\ai-wrapped instead of global client directories.

.PARAMETER Link
  Alias: -Symlink. Create an NTFS directory junction pointing to the repository skill
  folder (auto-syncs with git pull; falls back to copying if junction creation fails).

.PARAMETER Uninstall
  Remove the installed ai-wrapped skill from the selected target(s) or project.

.PARAMETER Help
  Alias: -h. Show usage instructions and exit without making changes.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install.ps1 -Target all

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install.ps1 -Target agents -Symlink

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\install.ps1 -Project C:\path\to\my-project
#>

[CmdletBinding()]
param(
  [ValidateSet("all", "antigravity", "claude", "codex", "agents", "gemini", "opencode", "kimi", "cursor", "workbuddy", "codebuddy", "openclaw", "qclaw")]
  [string]$Target = "all",
  [string]$Project = "",
  [Alias("Symlink")]
  [switch]$Link,
  [switch]$Uninstall,
  [Alias("h")]
  [switch]$Help
)

$ErrorActionPreference = "Stop"

function Show-Usage {
  Write-Host "Usage: powershell -ExecutionPolicy Bypass -File .\install.ps1 [options]"
  Write-Host ""
  Write-Host "Options:"
  Write-Host "  -Target <all|antigravity|claude|codex|agents|gemini|opencode|kimi|cursor|workbuddy|codebuddy|openclaw|qclaw>"
  Write-Host "                             Target AI client(s) (default: all)"
  Write-Host "  -Project <path>            Install into <path>\.agents\skills\ai-wrapped"
  Write-Host "  -Link, -Symlink            Use NTFS junction instead of copying (auto-syncs with git pull)"
  Write-Host "  -Uninstall                 Remove installed ai-wrapped skill"
  Write-Host "  -Help, -h, -?              Show this help"
}

if ($Help) {
  Show-Usage
  exit 0
}

if (-not ("AiWrappedPathUtil" -as [type])) {
  try {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32.SafeHandles;

public static class AiWrappedPathUtil {
  private const uint FILE_SHARE_READ = 0x00000001;
  private const uint FILE_SHARE_WRITE = 0x00000002;
  private const uint FILE_SHARE_DELETE = 0x00000004;
  private const uint OPEN_EXISTING = 3;
  private const uint FILE_FLAG_BACKUP_SEMANTICS = 0x02000000;
  private const uint VOLUME_NAME_DOS = 0x0;

  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  private static extern SafeFileHandle CreateFileW(
    string lpFileName,
    uint dwDesiredAccess,
    uint dwShareMode,
    IntPtr lpSecurityAttributes,
    uint dwCreationDisposition,
    uint dwFlagsAndAttributes,
    IntPtr hTemplateFile);

  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
  private static extern uint GetFinalPathNameByHandleW(
    SafeFileHandle hFile,
    StringBuilder lpszFilePath,
    uint cchFilePath,
    uint dwFlags);

  public static string GetFinalPath(string path) {
    using (SafeFileHandle handle = CreateFileW(
      path,
      0,
      FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
      IntPtr.Zero,
      OPEN_EXISTING,
      FILE_FLAG_BACKUP_SEMANTICS,
      IntPtr.Zero)) {
      if (handle.IsInvalid) {
        return null;
      }
      StringBuilder sb = new StringBuilder(260);
      uint written = GetFinalPathNameByHandleW(handle, sb, (uint)sb.Capacity, VOLUME_NAME_DOS);
      if (written == 0) {
        return null;
      }
      if (written >= sb.Capacity) {
        sb = new StringBuilder((int)written + 1);
        written = GetFinalPathNameByHandleW(handle, sb, (uint)sb.Capacity, VOLUME_NAME_DOS);
        if (written == 0 || written >= sb.Capacity) {
          return null;
        }
      }
      string result = sb.ToString();
      if (result.StartsWith("\\\\?\\UNC\\", StringComparison.OrdinalIgnoreCase)) {
        return "\\\\" + result.Substring(8);
      }
      if (result.StartsWith("\\\\?\\", StringComparison.Ordinal)) {
        return result.Substring(4);
      }
      return result;
    }
  }
}
'@
  } catch {}
}

function Trim-NonRootSlash([string]$PathValue) {
  $trimmed = $PathValue.TrimEnd('\', '/')
  if ($trimmed.Length -eq 2 -and $trimmed[1] -eq ':') {
    return $trimmed + "\"
  }
  return $trimmed
}

function Get-PathItem([string]$PathValue) {
  $item = Get-Item -LiteralPath $PathValue -Force -ErrorAction SilentlyContinue
  if ($null -ne $item) { return $item }
  if ([IO.Directory]::Exists($PathValue)) { return (New-Object IO.DirectoryInfo $PathValue) }
  if ([IO.File]::Exists($PathValue)) { return (New-Object IO.FileInfo $PathValue) }
  return $null
}

function Resolve-ExistingPath([string]$ExistingPath) {
  if ("AiWrappedPathUtil" -as [type]) {
    try {
      $final = [AiWrappedPathUtil]::GetFinalPath($ExistingPath)
      if (-not [string]::IsNullOrEmpty($final)) {
        return Trim-NonRootSlash ([IO.Path]::GetFullPath($final))
      }
    } catch {}
  }
  $cur = $ExistingPath
  for ($depth = 0; $depth -lt 16; $depth++) {
    $item = Get-PathItem $cur
    if ($null -eq $item) { break }
    if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { break }
    $targetProp = $null
    try { $targetProp = $item.Target } catch {}
    if ($null -eq $targetProp) { break }
    $t = if ($targetProp -is [Array]) { [string]$targetProp[0] } else { [string]$targetProp }
    if ([string]::IsNullOrWhiteSpace($t)) { break }
    if ($t.StartsWith("\??\")) { $t = $t.Substring(4) }
    if (-not [IO.Path]::IsPathRooted($t)) {
      $p = [IO.Path]::GetDirectoryName($cur)
      if ($p) { $t = Join-Path $p $t }
    }
    $cur = [IO.Path]::GetFullPath($t)
  }
  return Trim-NonRootSlash ([IO.Path]::GetFullPath($cur))
}

function Normalize-Path([string]$PathValue) {
  $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PathValue)
  $full = Trim-NonRootSlash ([IO.Path]::GetFullPath($full))
  $suffix = New-Object System.Collections.Generic.List[string]
  $cur = $full
  while ($true) {
    $item = Get-PathItem $cur
    if ($null -ne $item) {
      $resolved = Resolve-ExistingPath $cur
      for ($i = $suffix.Count - 1; $i -ge 0; $i--) {
        $resolved = Join-Path $resolved $suffix[$i]
      }
      return Trim-NonRootSlash ([IO.Path]::GetFullPath($resolved))
    }
    $parent = [IO.Path]::GetDirectoryName($cur)
    $leaf = [IO.Path]::GetFileName($cur)
    if ([string]::IsNullOrEmpty($parent) -or ($parent -eq $cur)) {
      break
    }
    $suffix.Add($leaf)
    $cur = Trim-NonRootSlash $parent
  }
  return $full
}

function Test-PathOverlap([string]$A, [string]$B) {
  $aNorm = $A.TrimEnd('\', '/').ToLowerInvariant()
  $bNorm = $B.TrimEnd('\', '/').ToLowerInvariant()
  return ($aNorm -eq $bNorm) -or $aNorm.StartsWith($bNorm + "\") -or $bNorm.StartsWith($aNorm + "\")
}

function Move-Entry([string]$From, [string]$To) {
  $item = Get-PathItem $From
  if ($null -eq $item) {
    throw "Cannot move missing path: $From"
  }
  if ($item -is [IO.DirectoryInfo]) {
    [IO.Directory]::Move($From, $To)
  } else {
    [IO.File]::Move($From, $To)
  }
}

function Remove-Destination([string]$Dest) {
  $item = Get-PathItem $Dest
  if ($null -eq $item) { return }
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
    if ($item -is [IO.DirectoryInfo]) {
      [IO.Directory]::Delete($Dest)
    } else {
      [IO.File]::Delete($Dest)
    }
  } elseif ($item -is [IO.DirectoryInfo]) {
    Remove-Item -LiteralPath $Dest -Recurse -Force
  } else {
    [IO.File]::Delete($Dest)
  }
}

$SkillName = "ai-wrapped"
$RepoReal = Normalize-Path $PSScriptRoot
$SkillSrc = Normalize-Path (Join-Path $PSScriptRoot "skills\$SkillName")

if (-not (Test-Path -LiteralPath (Join-Path $SkillSrc "SKILL.md") -PathType Leaf)) {
  Write-Error "Skill source not found at $SkillSrc"
  exit 1
}

if ($PSBoundParameters.ContainsKey("Project") -and [string]::IsNullOrWhiteSpace($Project)) {
  Write-Error "-Project requires a non-empty path"
  exit 1
}

function Install-One([string]$DestParent) {
  $DestParent = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DestParent)
  $Dest = Join-Path $DestParent $SkillName
  $destItem = Get-PathItem $Dest
  $isReparse = ($null -ne $destItem) -and [bool]($destItem.Attributes -band [IO.FileAttributes]::ReparsePoint)
  $destParentReal = Normalize-Path $DestParent
  if ($isReparse -or ($null -eq $destItem)) {
    $destNorm = Trim-NonRootSlash ([IO.Path]::GetFullPath((Join-Path $destParentReal $SkillName)))
  } else {
    $destNorm = Normalize-Path $Dest
  }
  if ((Test-PathOverlap $destNorm $SkillSrc) -or (Test-PathOverlap $destNorm $RepoReal)) {
    Write-Error "Refused (destination overlaps skill source or repo): $Dest"
    exit 1
  }
  if ($Uninstall) {
    if ($null -ne $destItem) {
      Remove-Destination $Dest
      Write-Host "Removed: $Dest"
    } else {
      Write-Host "Not installed: $Dest"
    }
    return
  }
  [IO.Directory]::CreateDirectory($DestParent) | Out-Null
  $destItem = Get-PathItem $Dest
  $isReparse = ($null -ne $destItem) -and [bool]($destItem.Attributes -band [IO.FileAttributes]::ReparsePoint)
  $destParentReal = Normalize-Path $DestParent
  if ($isReparse -or ($null -eq $destItem)) {
    $destNorm = Trim-NonRootSlash ([IO.Path]::GetFullPath((Join-Path $destParentReal $SkillName)))
  } else {
    $destNorm = Normalize-Path $Dest
  }
  if ((Test-PathOverlap $destNorm $SkillSrc) -or (Test-PathOverlap $destNorm $RepoReal)) {
    Write-Error "Refused (destination overlaps skill source or repo): $Dest"
    exit 1
  }
  $Id = [Guid]::NewGuid().ToString("N")
  $Stage = Join-Path $DestParent ".$SkillName.stage.$Id"
  $Backup = Join-Path $DestParent ".$SkillName.bak.$Id"
  $linked = $false
  $backedUp = $false
  try {
    if ($Link) {
      if ($null -ne (Get-PathItem $Dest)) {
        Move-Entry $Dest $Backup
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
        ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
    }
    foreach ($required in @(
      "SKILL.md",
      "scripts\collect_chats.py",
      "scripts\render_wrapped.py",
      "scripts\export_cards.py",
      "assets\chronicle-2026.json",
      "assets\cards\catalog.json",
      "assets\family-mono-icons.json"
    )) {
      if (-not (Test-Path -LiteralPath (Join-Path $Stage $required) -PathType Leaf)) {
        throw "Staged skill missing $required for $Dest"
      }
    }
    if (-not $backedUp -and ($null -ne (Get-PathItem $Dest))) {
      Move-Entry $Dest $Backup
      $backedUp = $true
    }
    Move-Entry $Stage $Dest
  } catch {
    if ($backedUp) {
      try { Move-Entry $Backup $Dest }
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
  $projSkills = Join-Path $Project ".agents\skills"
  Install-One $projSkills
  if ($Uninstall) {
    Write-Host "Uninstall complete."
  } else {
    $projDest = Join-Path $projSkills $SkillName
    Write-Host "Done! Project skill ready in $projDest"
  }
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
    # Detect optional clients BEFORE installing core targets; never treat bare .gemini
    # (created by Antigravity's .gemini\config\skills) as a Gemini CLI installation.
    $hasGeminiCli = (Test-Path -LiteralPath (Join-Path $HomeDir ".gemini\skills") -PathType Container) -or
                    (Test-Path -LiteralPath (Join-Path $HomeDir ".gemini\tmp") -PathType Container) -or
                    (Test-Path -LiteralPath (Join-Path $HomeDir ".gemini\settings.json") -PathType Leaf)
    if ($hasGeminiCli) {
      $Dirs += (Join-Path $HomeDir ".gemini\skills")
    }
    foreach ($opt in @(".config\opencode", ".kimi", ".cursor", ".workbuddy-ai", ".workbuddy", ".codebuddy", ".openclaw", ".qclaw")) {
      if (Test-Path -LiteralPath (Join-Path $HomeDir $opt) -PathType Container) {
        $Dirs += (Join-Path $HomeDir "$opt\skills")
      }
    }
  }
  "antigravity" { $Dirs += (Join-Path $HomeDir ".gemini\config\skills") }
  "claude"      { $Dirs += (Join-Path $HomeDir ".claude\skills") }
  "codex"       { $Dirs += (Join-Path $HomeDir ".codex\skills") }
  "agents"      { $Dirs += (Join-Path $HomeDir ".agents\skills") }
  "gemini"      { $Dirs += (Join-Path $HomeDir ".gemini\skills") }
  "opencode"    { $Dirs += (Join-Path $HomeDir ".config\opencode\skills") }
  "kimi"        { $Dirs += (Join-Path $HomeDir ".kimi\skills") }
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
  Write-Host "If AI Wrapped makes your day, a Star on GitHub keeps it easy to find: https://github.com/yushu-ing/ai-wrapped"
}
