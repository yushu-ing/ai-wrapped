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
  --target <all|antigravity|claude|codex|agents|gemini|opencode|kimi|cursor|workbuddy|codebuddy|openclaw|qclaw>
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
  if [[ "${target}" != /* ]]; then
    target="$(pwd -P)/${target}"
  fi
  while [[ "${target}" != "/" && "${target}" == */ ]]; do
    target="${target%/}"
  done

  local cur="${target}"
  local suffix=""
  while [[ ! -d "${cur}" ]]; do
    local base parent
    base="$(basename "${cur}")"
    parent="$(dirname "${cur}")"
    if [[ "${parent}" == "${cur}" ]]; then
      break
    fi
    if [[ -n "${suffix}" ]]; then
      suffix="${base}/${suffix}"
    else
      suffix="${base}"
    fi
    cur="${parent}"
  done

  local resolved
  if [[ -d "${cur}" ]]; then
    resolved="$(cd "${cur}" 2>/dev/null && pwd -P)" || resolved="${cur}"
  else
    resolved="${cur}"
  fi

  if [[ -n "${suffix}" ]]; then
    local -a parts=()
    IFS='/' read -r -a parts <<< "${suffix}"
    local comp
    for comp in ${parts[@]+"${parts[@]}"}; do
      if [[ -z "${comp}" || "${comp}" == "." ]]; then
        continue
      elif [[ "${comp}" == ".." ]]; then
        if [[ "${resolved}" != "/" ]]; then
          resolved="$(dirname "${resolved}")"
        fi
      else
        if [[ "${resolved}" == "/" ]]; then
          resolved="/${comp}"
        else
          resolved="${resolved}/${comp}"
        fi
      fi
      if [[ -d "${resolved}" ]]; then
        resolved="$(cd "${resolved}" 2>/dev/null && pwd -P)" || true
      fi
    done
  fi

  printf '%s\n' "${resolved}"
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
  local dest_parent_real dest_real

  dest_parent_real="$(resolve_path "${dest_parent}")"
  if [[ -L "${dest}" ]]; then
    dest_real="${dest_parent_real%/}/${SKILL_NAME}"
  elif [[ -e "${dest}" ]]; then
    dest_real="$(resolve_path "${dest}")"
  else
    dest_real="${dest_parent_real%/}/${SKILL_NAME}"
  fi

  if is_same_or_nested "${dest_real}" "${SRC_REAL}" || is_same_or_nested "${dest_real}" "${REPO_REAL}"; then
    echo "Refused (destination overlaps skill source or repo): ${dest}" >&2
    return 1
  fi

  if [[ "${UNINSTALL}" == true ]]; then
    if [[ -L "${dest}" ]]; then
      rm -f "${dest}"
      echo "Removed link: ${dest}"
    elif [[ -d "${dest}" ]]; then
      rm -rf "${dest}"
      echo "Removed: ${dest}"
    elif [[ -e "${dest}" ]]; then
      rm -f "${dest}"
      echo "Removed: ${dest}"
    else
      echo "Not installed: ${dest}"
    fi
    return 0
  fi

  mkdir -p "${dest_parent}"
  dest_parent_real="$(resolve_path "${dest_parent}")"
  if [[ -L "${dest}" ]]; then
    dest_real="${dest_parent_real%/}/${SKILL_NAME}"
  else
    dest_real="$(resolve_path "${dest}")"
  fi
  if is_same_or_nested "${dest_real}" "${SRC_REAL}" || is_same_or_nested "${dest_real}" "${REPO_REAL}"; then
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
    for required in \
      SKILL.md \
      scripts/collect_chats.py \
      scripts/render_wrapped.py \
      scripts/export_cards.py \
      assets/chronicle-2026.json \
      assets/cards/catalog.json \
      assets/family-mono-icons.json; do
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
    # Detect optional clients BEFORE installing core targets; never treat bare ~/.gemini
    # (created by Antigravity's ~/.gemini/config/skills) as a Gemini CLI installation.
    if [[ -d "${HOME}/.gemini/skills" || -d "${HOME}/.gemini/tmp" || -f "${HOME}/.gemini/settings.json" ]]; then
      TARGET_DIRS+=("${HOME}/.gemini/skills")
    fi
    for opt in .config/opencode .kimi .cursor .workbuddy-ai .workbuddy .codebuddy .openclaw .qclaw; do
      [[ -d "${HOME}/${opt}" ]] && TARGET_DIRS+=("${HOME}/${opt}/skills")
    done
    ;;
  antigravity) TARGET_DIRS=("${HOME}/.gemini/config/skills") ;;
  claude)      TARGET_DIRS=("${HOME}/.claude/skills") ;;
  codex)       TARGET_DIRS=("${HOME}/.codex/skills") ;;
  agents)      TARGET_DIRS=("${HOME}/.agents/skills") ;;
  gemini)      TARGET_DIRS=("${HOME}/.gemini/skills") ;;
  opencode)    TARGET_DIRS=("${HOME}/.config/opencode/skills") ;;
  kimi)        TARGET_DIRS=("${HOME}/.kimi/skills") ;;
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
  echo "If AI Wrapped makes your day, a Star on GitHub keeps it easy to find: https://github.com/yushu-ing/ai-wrapped"
fi
