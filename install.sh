#!/usr/bin/env bash
# Install (or uninstall) the job-agent skills into Claude Code and Codex.
# Skills are symlinked, not copied: scripts resolve ../_shared/ through the
# symlink back into this repo, so a copy would break them.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS=(career-setup ats-score)
HARNESS_DIRS=("$HOME/.claude/skills" "$HOME/.codex/skills")

uninstall() {
  for dir in "${HARNESS_DIRS[@]}"; do
    for name in "${SKILLS[@]}"; do
      link="$dir/$name"
      if [ -L "$link" ] && [[ "$(readlink "$link")" == "$REPO_DIR"* ]]; then
        rm "$link"
        echo "removed $link"
      fi
    done
  done
  echo "Uninstalled. Personal data in ~/.job-agent was left untouched."
}

if [ "${1:-}" = "--uninstall" ]; then
  uninstall
  exit 0
fi

mkdir -p "$HOME/.job-agent" "${HARNESS_DIRS[@]}"

for dir in "${HARNESS_DIRS[@]}"; do
  for name in "${SKILLS[@]}"; do
    ln -sfn "$REPO_DIR/skills/$name" "$dir/$name"
    echo "linked $dir/$name -> $REPO_DIR/skills/$name"
  done
done

chmod +x "$REPO_DIR"/skills/_shared/*.py "$REPO_DIR"/skills/*/scripts/*.py 2>/dev/null || true

echo
if command -v claude >/dev/null 2>&1; then
  echo "claude CLI: $(claude --version)"
elif [ -x "$HOME/.local/bin/claude" ]; then
  echo "claude CLI found at ~/.local/bin/claude (not on PATH; scripts handle this)"
else
  echo "WARNING: claude CLI not found. The interview and scoring need it. Install Claude Code first."
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "WARNING: python3 not found. All skill scripts need it."
fi

if [ -z "${ANAKIN_API_KEY:-}" ]; then
  echo "NOTE: ANAKIN_API_KEY is not set. Job-posting URLs cannot be scraped;"
  echo "      the ats-score skill will ask you to paste the posting text instead."
fi

echo "Done. Skills available in Claude Code and Codex: /career-setup, /ats-score"
