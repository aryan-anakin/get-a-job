#!/usr/bin/env bash
# Install (or uninstall) the job-agent skills into Claude Code and Codex.
# Skills are symlinked, not copied: scripts resolve ../_shared/ through the
# symlink back into this repo, so a copy would break them.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS=(career-setup ats-score check-fit)
HARNESS_DIRS=("$HOME/.claude/skills" "$HOME/.codex/skills")
# Slash commands: same markdown file, symlinked into each harness's command
# dir (Claude Code reads ~/.claude/commands, Codex reads ~/.codex/prompts).
COMMANDS=(update-resume check-fit ats-score)
COMMAND_DIRS=("$HOME/.claude/commands" "$HOME/.codex/prompts")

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
  for dir in "${COMMAND_DIRS[@]}"; do
    for name in "${COMMANDS[@]}"; do
      link="$dir/$name.md"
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

mkdir -p "$HOME/.job-agent" "${HARNESS_DIRS[@]}" "${COMMAND_DIRS[@]}"

for dir in "${HARNESS_DIRS[@]}"; do
  for name in "${SKILLS[@]}"; do
    ln -sfn "$REPO_DIR/skills/$name" "$dir/$name"
    echo "linked $dir/$name -> $REPO_DIR/skills/$name"
  done
done

for dir in "${COMMAND_DIRS[@]}"; do
  for name in "${COMMANDS[@]}"; do
    ln -sfn "$REPO_DIR/commands/$name.md" "$dir/$name.md"
    echo "linked $dir/$name.md -> $REPO_DIR/commands/$name.md"
  done
done

chmod +x "$REPO_DIR"/skills/_shared/*.py "$REPO_DIR"/skills/*/scripts/*.py 2>/dev/null || true

echo
CLAUDE_BIN=""
if command -v claude >/dev/null 2>&1; then
  CLAUDE_BIN="$(command -v claude)"
  echo "claude CLI: $(claude --version)"
elif [ -x "$HOME/.local/bin/claude" ]; then
  CLAUDE_BIN="$HOME/.local/bin/claude"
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

echo "Done. Available in Claude Code and Codex:"
echo "  /update-resume  interview, then build your master resume"
echo "  /check-fit URL  fast 0-10 fit read on a posting"
echo "  /ats-score URL  full ATS + callback-odds screen, with tailoring"

# Hand this terminal over to Claude Code and kick off the interview. Only when
# running interactively (a real TTY) and claude is installed; otherwise (piped
# installs, CI, or invocation from inside another agent) just print the command
# so nothing hangs. --no-auto-launch skips this entirely.
KICKOFF="Use the career-setup skill to interview me and build my profile and master resume. Start now."
if [ "${1:-}" = "--no-auto-launch" ]; then
  echo "Next: run  claude \"$KICKOFF\""
elif [ -n "$CLAUDE_BIN" ] && [ -t 0 ] && [ -t 1 ]; then
  echo
  echo "Starting your career setup interview in Claude Code..."
  exec "$CLAUDE_BIN" "$KICKOFF"
else
  echo "Next: run  claude \"$KICKOFF\""
fi
