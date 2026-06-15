#!/usr/bin/env bash
# Set the current session id for this working tree.
#
# Writes the per-tree pointer file `.claude/.current-session`. One active session
# per working tree (enforced at /mar:session-start), so a single per-tree pointer
# is all that's needed — parallel sessions live in separate git worktrees, each
# with its own gitignored pointer.
#
# Usage: set-session.sh <session-id>
# Usage: set-session.sh --clear        (removes the pointer)

set -euo pipefail

repo_root() {
  git rev-parse --show-toplevel 2>/dev/null || pwd
}

ROOT="$(repo_root)"
POINTER="$ROOT/.claude/.current-session"
mkdir -p "$ROOT/.claude"

if [[ "${1:-}" == "--clear" ]]; then
  rm -f "$POINTER"
  exit 0
fi

SESSION_ID="${1:?usage: set-session.sh <session-id> | --clear}"
printf "%s" "$SESSION_ID" > "$POINTER"
