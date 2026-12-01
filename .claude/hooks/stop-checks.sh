#!/usr/bin/env bash
# Stop hook: before an agent ends its turn, the fast checks run on the parts it changed (uncommitted
# or not yet pushed). Exit 2 sends the failure back so the agent fixes it. make check is the full gate.
set -uo pipefail
[ "$(jq -r '.stop_hook_active // false')" = "true" ] && exit 0
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

changed=$( { git diff --name-only HEAD; git diff --name-only '@{upstream}..HEAD' 2>/dev/null; git ls-files --others --exclude-standard; } | sort -u)
[ -z "$changed" ] && exit 0

fail=""
if grep -q '^backend/' <<<"$changed"; then
  (cd backend && uv run -q ruff check . && uv run -q ruff format --check . && uv run -q pyright) >/tmp/aary-stop-backend.log 2>&1 \
    || fail+=$'\nbackend (ruff, pyright):\n'"$(tail -30 /tmp/aary-stop-backend.log)"
fi
if grep -q '^frontend/' <<<"$changed"; then
  (cd frontend && pnpm -s lint && pnpm exec tsc --noEmit && pnpm -s check:messages) >/tmp/aary-stop-frontend.log 2>&1 \
    || fail+=$'\nfrontend (eslint, tsc, messages):\n'"$(tail -30 /tmp/aary-stop-frontend.log)"
fi
[ -z "$fail" ] && exit 0
echo "Fast checks fail on your changes; fix them before stopping:$fail" >&2
exit 2
