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

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Options:
  --target <all|antigravity|claude|codex|agents|cursor>   Target AI client(s) (default: all)
  --project <path>                                        Install into <path>/.agents/skills/ai-wrapped
  --symlink                                               Use symlinks instead of copying (auto-syncs with git pull)
  --uninstall                                             Remove installed ai-wrapped skill
  -h, --help                                              Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --project) PROJECT_DIR="$2"; shift 2 ;;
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

install_one() {
  local dest_parent="$1"
  local dest="${dest_parent}/${SKILL_NAME}"

  if [[ "${UNINSTALL}" == true ]]; then
    if [[ -L "${dest}" || -d "${dest}" ]]; then
      rm -rf "${dest}"
      echo "Removed: ${dest}"
    else
      echo "Not installed: ${dest}"
    fi
    return 0
  fi

  mkdir -p "${dest_parent}"
  rm -rf "${dest}"
  if [[ "${USE_SYMLINK}" == true ]]; then
    ln -s "${SKILL_SRC}" "${dest}"
    echo "Linked:  ${dest} -> ${SKILL_SRC}"
  else
    cp -R "${SKILL_SRC}" "${dest}"
    chmod +x "${dest}/scripts/"*.py 2>/dev/null || true
    echo "Copied:  ${dest}"
  fi
}

if [[ -n "${PROJECT_DIR}" ]]; then
  install_one "${PROJECT_DIR}/.agents/skills"
  echo "Done! Project skill ready in ${PROJECT_DIR}/.agents/skills/${SKILL_NAME}"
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
    if [[ -d "${HOME}/.cursor" ]]; then
      TARGET_DIRS+=("${HOME}/.cursor/skills")
    fi
    ;;
  antigravity) TARGET_DIRS=("${HOME}/.gemini/config/skills") ;;
  claude)      TARGET_DIRS=("${HOME}/.claude/skills") ;;
  codex)       TARGET_DIRS=("${HOME}/.codex/skills") ;;
  agents)      TARGET_DIRS=("${HOME}/.agents/skills") ;;
  cursor)      TARGET_DIRS=("${HOME}/.cursor/skills") ;;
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
  echo "  「帮我生成今年的 AI 年终总结（按月 + Spotify 排版）」"
fi
