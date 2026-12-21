#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_SRC="${SCRIPT_DIR}/skill/video-growth-engine"

MODE="global"
WORKSPACE_DIR=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --workspace)
      MODE="workspace"
      WORKSPACE_DIR="$2"
      shift 2
      ;;
    --copy)
      COPY_MODE=1
      shift
      ;;
    -h|--help)
      echo "Usage: ./install.sh [--workspace /path/to/project] [--copy]"
      echo "  Default: installs symlink into ~/.gemini/config/skills/video-growth-engine and ~/.agents/skills/video-growth-engine"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

install_target() {
  local dest="$1"
  mkdir -p "$(dirname "$dest")"
  rm -rf "$dest"
  if [[ "${COPY_MODE:-0}" == "1" ]]; then
    cp -R "$SKILL_SRC" "$dest"
    echo "[OK] Copied skill to: $dest"
  else
    ln -s "$SKILL_SRC" "$dest"
    echo "[OK] Linked skill to: $dest -> $SKILL_SRC"
  fi
}

if [[ "$MODE" == "workspace" ]]; then
  if [[ -z "$WORKSPACE_DIR" ]]; then
    echo "Error: --workspace requires a directory path" >&2
    exit 1
  fi
  install_target "${WORKSPACE_DIR}/.agents/skills/video-growth-engine"
else
  install_target "${HOME}/.gemini/config/skills/video-growth-engine"
  install_target "${HOME}/.agents/skills/video-growth-engine"
fi

echo "Done. Copy skill/video-growth-engine/templates/config.example.yaml to your project as config.yaml to get started."
