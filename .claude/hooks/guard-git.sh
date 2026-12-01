#!/usr/bin/env bash
# PreToolUse hook (Bash): enforces the git rules of AGENTS.md before a command runs.
# Exit 2 blocks the command and shows the reason to the agent.
set -euo pipefail
cmd=$(jq -r '.tool_input.command // ""')

block() { echo "blocked by .claude/hooks/guard-git.sh: $1" >&2; exit 2; }

if grep -Eq '(^|[;&| ])git( -C [^ ]+)? commit' <<<"$cmd"; then
  branch=$(git -C "${CLAUDE_PROJECT_DIR:-.}" branch --show-current 2>/dev/null || true)
  [ "$branch" = "main" ] && block "only the owner commits to main"
  grep -Eqi 'co-authored-by|generated with (claude|ai)' <<<"$cmd" && block "no AI attribution in commit messages"
fi
# Only within the push command itself (up to the next ; & |), not the rest of the line.
grep -Eq '(^|[;&| ])git( -C [^ ]+)? push[^;&|]*( --force| -f( |$)| \+[^ ])' <<<"$cmd" && block "never force-push"
grep -Eq '(^|[;&| ])git( -C [^ ]+)? push[^;&|]*[ :]main( |$)' <<<"$cmd" && block "only the owner touches main"
# Pull requests go into dev only.
if grep -Eq '(^|[;&| ])gh pr create' <<<"$cmd"; then
  grep -Eq '(--base|-B)[ =]dev( |$)' <<<"$cmd" || block "pull requests need --base dev (never main)"
fi
exit 0
