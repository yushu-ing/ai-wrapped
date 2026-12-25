#!/usr/bin/env bash
set -euo pipefail

# AI Wrapped Skill Installer (macOS / Linux)
# Supports Antigravity (~/.gemini/config/skills), Claude Code (~/.claude/skills),
# Codex (~/.codex/skills), Cursor (~/.cursor/skills), and universal ~/.agents/skills.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_NAME="ai-wrapped"
SKILL_SRC="${SCRIPT_DIR}/skills/${SKILL_NAME}"

TARGET="all"
USE_SYMLINK=false
UNINSTALL=false
PROJECT_DIR=""
PROJECT_SET=false

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Options:
  --target <all|antigravity|claude|codex|agents|cursor|workbuddy|codebuddy|openclaw|qclaw>
                                                          Target AI client(s) (default: all)
  --project <path>                                        Install into <path>/.agents/skills/ai-wrapped
  --symlink                                               Use symlinks instead of copying (auto-syncs with git pull)
  --uninstall                                             Remove installed ai-wrapped skill
  -h, --help                                              Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      [[ $# -ge 2 && -n "$2" ]] || { echo "Error: --target requires a non-empty value" >&2; exit 1; }
      TARGET="$2"; shift 2 ;;
    --project)
      [[ $# -ge 2 && -n "$2" ]] || { echo "Error: --project requires a non-empty path" >&2; exit 1; }
      PROJECT_DIR="$2"; PROJECT_SET=true; shift 2 ;;
    --symlink) USE_SYMLINK=true; shift ;;
    --uninstall) UNINSTALL=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage; exit 1 ;;
  esac
done

if [[ ! -f "${SKILL_SRC}/SKILL.md" ]]; then
  echo "Error: skill source not found at ${SKILL_SRC}" >&2
  exit 1
fi

resolve_path() {
  local target="$1"
  if [[ -d "${target}" ]]; then
    (cd "${target}" 2>/dev/null && pwd -P)
    return 0
  fi
  local parent base
  parent="$(dirname "${target}")"
  base="$(basename "${target}")"
  if [[ -d "${parent}" ]]; then
    printf '%s/%s\n' "$(cd "${parent}" 2>/dev/null && pwd -P)" "${base}"
  else
    printf '%s\n' "${target}"
  fi
}

is_same_or_nested() {
  local a="${1%/}" b="${2%/}"
  [[ "${a}" == "${b}" || "${a}" == "${b}/"* || "${b}" == "${a}/"* ]]
}

REPO_REAL="$(resolve_path "${SCRIPT_DIR}")"
SRC_REAL="$(resolve_path "${SKILL_SRC}")"

install_one() {
  local dest_parent="$1"
  local dest="${dest_parent}/${SKILL_NAME}"
  local dest_real=""

  if [[ -L "${dest}" ]]; then
    dest_real=""
  elif [[ -e "${dest}" ]]; then
    dest_real="$(resolve_path "${dest}")"
  elif [[ -d "${dest_parent}" ]]; then
    dest_real="$(resolve_path "${dest}")"
  fi

  if [[ -n "${dest_real}" ]]; then
    if is_same_or_nested "${dest_real}" "${SRC_REAL}" || is_same_or_nested "${dest_real}" "${REPO_REAL}"; then
      echo "Refused (destination overlaps skill source or repo): ${dest}" >&2
      return 1
    fi
  fi

  if [[ "${UNINSTALL}" == true ]]; then
    if [[ -L "${dest}" ]]; then
      rm -f "${dest}"
      echo "Removed link: ${dest}"
    elif [[ -d "${dest}" ]]; then
      rm -rf "${dest}"
      echo "Removed: ${dest}"
    else
      echo "Not installed: ${dest}"
    fi
    return 0
  fi

  mkdir -p "${dest_parent}"
  dest_real="$(resolve_path "${dest}")"
  if [[ ! -L "${dest}" ]] && (is_same_or_nested "${dest_real}" "${SRC_REAL}" || is_same_or_nested "${dest_real}" "${REPO_REAL}"); then
    echo "Refused (destination overlaps skill source or repo): ${dest}" >&2
    return 1
  fi

  # Use a private directory on the destination volume so both moves are renames.
  (
    local work stage backup required linked=false
    work="$(mktemp -d "${dest_parent}/.${SKILL_NAME}.XXXXXXXX")"
    stage="${work}/stage"
    backup="${work}/backup"
    finish_install() {
      local status=$?
      if [[ $status -ne 0 && ( -e "$backup" || -L "$backup" ) ]]; then
        if [[ -e "$dest" || -L "$dest" ]] || ! mv "$backup" "$dest"; then
          echo "Error: previous installation retained at $backup" >&2
          exit 1
        fi
      fi
      rm -rf "$work"
      exit "$status"
    }
    trap finish_install EXIT

    if [[ "$USE_SYMLINK" == true ]]; then
      if [[ -e "$dest" || -L "$dest" ]]; then
        mv "$dest" "$backup"
      fi
      if ln -s "$SRC_REAL" "$stage"; then
        linked=true
      else
        echo "Warning: symlink creation failed, falling back to copy." >&2
        rm -f "$stage"
      fi
    fi
    if [[ "$linked" == false ]]; then
      cp -R "$SRC_REAL" "$stage"
      find "$stage" -type d -name "__pycache__" -prune -exec rm -rf {} +
      find "$stage" -type f -name "*.pyc" -delete
      chmod +x "$stage/scripts/"*.py 2>/dev/null || true
    fi
    for required in SKILL.md scripts/collect_chats.py scripts/render_wrapped.py; do
      if [[ ! -f "$stage/$required" ]]; then
        echo "Error: staged skill missing $required for $dest" >&2
        exit 1
      fi
    done
    if [[ "$USE_SYMLINK" == false && ( -e "$dest" || -L "$dest" ) ]]; then
      mv "$dest" "$backup"
    fi
    mv "$stage" "$dest"
    if [[ "$linked" == true ]]; then
      echo "Linked:  $dest -> $SRC_REAL"
    else
      echo "Copied:  $dest"
    fi
  )
}

if [[ "${PROJECT_SET}" == true ]]; then
  install_one "${PROJECT_DIR}/.agents/skills"
  if [[ "$UNINSTALL" == true ]]; then
    echo "Uninstall complete."
  else
    echo "Done! Project skill ready in $PROJECT_DIR/.agents/skills/$SKILL_NAME"
  fi
  exit 0
fi

declare -a TARGET_DIRS=()
case "${TARGET}" in
  all)
    TARGET_DIRS=(
      "${HOME}/.gemini/config/skills"
      "${HOME}/.claude/skills"
      "${HOME}/.codex/skills"
      "${HOME}/.agents/skills"
    )
    for opt in .gemini .config/opencode .kimi; do
      [[ -d "$HOME/$opt" ]] && TARGET_DIRS+=("$HOME/$opt/skills")
    done
    [[ -d "${HOME}/.cursor" ]] && TARGET_DIRS+=("${HOME}/.cursor/skills")
    [[ -d "${HOME}/.workbuddy-ai" ]] && TARGET_DIRS+=("${HOME}/.workbuddy-ai/skills")
    [[ -d "${HOME}/.workbuddy" ]] && TARGET_DIRS+=("${HOME}/.workbuddy/skills")
    [[ -d "${HOME}/.codebuddy" ]] && TARGET_DIRS+=("${HOME}/.codebuddy/skills")
    [[ -d "${HOME}/.openclaw" ]] && TARGET_DIRS+=("${HOME}/.openclaw/skills")
    [[ -d "${HOME}/.qclaw" ]] && TARGET_DIRS+=("${HOME}/.qclaw/skills")
    ;;
  antigravity) TARGET_DIRS=("${HOME}/.gemini/config/skills") ;;
  claude)      TARGET_DIRS=("${HOME}/.claude/skills") ;;
  codex)       TARGET_DIRS=("${HOME}/.codex/skills") ;;
  agents)      TARGET_DIRS=("${HOME}/.agents/skills") ;;
  cursor)      TARGET_DIRS=("${HOME}/.cursor/skills") ;;
  workbuddy)   TARGET_DIRS=("${HOME}/.workbuddy-ai/skills" "${HOME}/.workbuddy/skills") ;;
  codebuddy)   TARGET_DIRS=("${HOME}/.codebuddy/skills") ;;
  openclaw)    TARGET_DIRS=("${HOME}/.openclaw/skills") ;;
  qclaw)       TARGET_DIRS=("${HOME}/.qclaw/skills") ;;
  *) echo "Unsupported target: ${TARGET}" >&2; exit 1 ;;
esac

for d in "${TARGET_DIRS[@]}"; do
  install_one "${d}"
done

if [[ "${UNINSTALL}" == true ]]; then
  echo "Uninstall complete."
else
  echo ""
  echo "Installed '${SKILL_NAME}'! Restart or start a new chat and say:"
  echo "  「帮我生成今年的 AI 年终总结，按月写，附一张分享海报」"
fi
