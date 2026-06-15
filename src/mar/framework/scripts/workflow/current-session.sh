#!/usr/bin/env bash
# Resolve the current session id for this working tree.
#
# Resolution order:
#   1. $MAR_SESSION_ID env var (explicit override)
#   2. .claude/.current-session (the per-tree session pointer)
#
# Invariant: one active session per working tree (enforced at /mar:session-start).
# Run parallel sessions in separate git worktrees — each tree carries its own
# gitignored .current-session pointer, so they never collide.
#
# Exits 0 with session id on stdout; exits 1 with message on stderr if none found.
#
# Used by every workflow slash command (plan, ship, status, approve, reject,
# continue, integrate, stop, replan, session-resume, session-list, session-archive).

set -euo pipefail

repo_root() {
  git rev-parse --show-toplevel 2>/dev/null || pwd
}

ROOT="$(repo_root)"

# 1. explicit env override
if [[ -n "${MAR_SESSION_ID:-}" ]]; then
  echo "$MAR_SESSION_ID"
  exit 0
fi

# 2. per-tree session pointer
POINTER="$ROOT/.claude/.current-session"
if [[ -f "$POINTER" ]]; then
  cat "$POINTER"
  exit 0
fi

echo "no current session — run /session-start or /session-resume" >&2
exit 1
