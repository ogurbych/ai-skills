#!/usr/bin/env bash
# Install skills from this repository for Claude Code, Antigravity and other agents.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE=""
COPY=0
SKILLS=()

usage() {
  cat <<'USAGE'
Usage: ./install.sh [skill ...] [--workspace DIR] [--copy] [--list]

  skill ...         Skills to install (default: all)
  --workspace DIR   Install into one project instead of your home folder
  --copy            Copy files instead of linking (links update with git pull)
  --list            Show available skills
USAGE
}

available() { for d in "$ROOT"/skills/*/; do [[ -f "$d/SKILL.md" ]] && basename "$d"; done; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --workspace) [[ $# -ge 2 ]] || { echo "Error: --workspace needs a folder" >&2; exit 1; }; WORKSPACE="$2"; shift 2 ;;
    --copy) COPY=1; shift ;;
    --list) available; exit 0 ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "Unknown option: $1" >&2; usage >&2; exit 1 ;;
    *) SKILLS+=("$1"); shift ;;
  esac
done
if [[ ${#SKILLS[@]} -eq 0 ]]; then
  while IFS= read -r s; do SKILLS+=("$s"); done < <(available)
fi

if [[ -n "$WORKSPACE" ]]; then
  TARGETS=("$WORKSPACE/.claude/skills" "$WORKSPACE/.agents/skills")
else
  TARGETS=("$HOME/.claude/skills" "$HOME/.gemini/config/skills" "$HOME/.agents/skills")
fi

for skill in "${SKILLS[@]}"; do
  src="$ROOT/skills/$skill"
  [[ -f "$src/SKILL.md" ]] || { echo "Error: no skill named '$skill'. Run ./install.sh --list" >&2; exit 1; }
  for target in "${TARGETS[@]}"; do
    dest="$target/$skill"
    # Replace links and earlier copies of the same skill; never delete anything else
    if [[ -e "$dest" && ! -L "$dest" ]] && ! grep -qs "^name: $skill\$" "$dest/SKILL.md"; then
      echo "Error: $dest exists and is not this skill. Move it away and run again." >&2; exit 1
    fi
    mkdir -p "$target"
    rm -rf "$dest"
    if [[ $COPY -eq 1 ]]; then cp -R "$src" "$dest"; else ln -s "$src" "$dest"; fi
    echo "[OK] $dest"
  done
done
