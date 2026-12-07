#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=1
fi

TARGETS=(
  "$HOME/.agents/skills"
  "$HOME/.claude/skills"
  "$HOME/.gemini/skills"
  "$HOME/.codex/skills"
)

for skill_dir in "$ROOT"/skills/*; do
  [[ -d "$skill_dir" ]] || continue
  skill_name="$(basename "$skill_dir")"
  for target_base in "${TARGETS[@]}"; do
    link_path="$target_base/$skill_name"
    if [[ "$DRY_RUN" -eq 1 ]]; then
      echo "[DRY-RUN] ln -sfn $skill_dir $link_path"
    else
      mkdir -p "$target_base"
      ln -sfn "$skill_dir" "$link_path"
      echo "Baglandi: $link_path -> $skill_dir"
    fi
  done
done
