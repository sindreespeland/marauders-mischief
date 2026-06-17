#!/usr/bin/env bash
# yolo-run.sh — launch a fully-autonomous YOLO program run with a real cost cap.
#
# The hard dollar stop lives at the *launch* of the headless agent process, not
# inside mar: a running session can't meter its own spend on either harness. This
# wrapper sets the harness's own cap so the whole run halts when it hits the limit.
#
#   Claude Code:  `--max-budget-usd N` is a genuine hard stop (verified flag,
#                 print mode only). When cumulative API spend hits N, the run
#                 ends with an error_max_budget_usd result.
#   Cursor CLI:   has NO per-run dollar cap and emits no cost in its output, so a
#                 $-per-run stop is NOT enforceable here. The only money backstop
#                 is account-level (on-demand billing OFF, or a monthly dashboard
#                 spend limit). This script enforces a wall-clock `timeout` for
#                 Cursor and refuses to pretend a $ cap is in force.
#
# Usage:
#   bash ops/workflow/scripts/yolo-run.sh <prd-file> --budget-usd <N> [options]
#
# Options:
#   --budget-usd <N>     Hard dollar cap (Claude Code only; required there).
#   --harness <h>        claude (default) | cursor.
#   --max-hours <H>      Wall-clock backstop via `timeout` (recommended always;
#                        the ONLY per-run lever on Cursor besides account limits).
#   --max-turns <M>      Agentic-turn cap (Claude Code only; a cheap runaway guard).
#   --model <name>       Pass through to the harness (pin a cheaper model to slow burn).
#   --drift-policy <p>   Forwarded to /mar:program-yolo (park-halt | auto-decide).
#   --                   Everything after `--` is forwarded verbatim to the yolo command.
#
# Examples:
#   bash ops/workflow/scripts/yolo-run.sh prd.md --budget-usd 100
#   bash ops/workflow/scripts/yolo-run.sh prd.md --budget-usd 100 --max-hours 8 --max-turns 400
#   bash ops/workflow/scripts/yolo-run.sh prd.md --harness cursor --max-hours 8   # no $ cap; account limit backstops
#
# Run this in a dedicated/throwaway worktree — YOLO builds unattended with
# permissions skipped, the same posture as `ralph`.

set -euo pipefail

PRD=""
BUDGET_USD=""
HARNESS="claude"
MAX_HOURS=""
MAX_TURNS=""
MODEL=""
DRIFT_POLICY=""
EXTRA=()

die() { echo "yolo-run: $*" >&2; exit 1; }

# First non-flag arg is the PRD file.
while [[ $# -gt 0 ]]; do
  case "$1" in
    --budget-usd)   BUDGET_USD="${2:-}"; shift 2 ;;
    --harness)      HARNESS="${2:-}"; shift 2 ;;
    --max-hours)    MAX_HOURS="${2:-}"; shift 2 ;;
    --max-turns)    MAX_TURNS="${2:-}"; shift 2 ;;
    --model)        MODEL="${2:-}"; shift 2 ;;
    --drift-policy) DRIFT_POLICY="${2:-}"; shift 2 ;;
    --)             shift; EXTRA+=("$@"); break ;;
    -h|--help)      sed -n '2,40p' "$0"; exit 0 ;;
    -*)             die "unknown option: $1 (forward extra yolo args after --)" ;;
    *)              [[ -z "$PRD" ]] && PRD="$1" || die "unexpected arg: $1"; shift ;;
  esac
done

[[ -n "$PRD" ]]      || die "PRD file is required. See --help."
[[ -f "$PRD" ]]      || die "PRD file not found: $PRD"
[[ -s "$PRD" ]]      || die "PRD file is empty: $PRD"

# Build the inner /mar:program-yolo invocation.
YOLO_CMD="/mar:program-yolo $PRD"
[[ -n "$DRIFT_POLICY" ]] && YOLO_CMD+=" --drift-policy $DRIFT_POLICY"
[[ -n "$MAX_HOURS"    ]] && YOLO_CMD+=" --budget hours=$MAX_HOURS"   # in-band graceful halt at a slice boundary
if [[ ${#EXTRA[@]} -gt 0 ]]; then YOLO_CMD+=" ${EXTRA[*]}"; fi

# Optional wall-clock wrapper.
TIMEOUT=()
if [[ -n "$MAX_HOURS" ]]; then
  command -v timeout >/dev/null 2>&1 || die "--max-hours needs the 'timeout' command (coreutils). Install it or drop --max-hours."
  TIMEOUT=(timeout "${MAX_HOURS}h")
fi

case "$HARNESS" in
  claude)
    command -v claude >/dev/null 2>&1 || die "'claude' CLI not on PATH."
    [[ -n "$BUDGET_USD" ]] || die "--budget-usd is required for the claude harness (it's the hard cost stop)."
    CMD=("${TIMEOUT[@]}" claude -p --dangerously-skip-permissions --max-budget-usd "$BUDGET_USD")
    [[ -n "$MAX_TURNS" ]] && CMD+=(--max-turns "$MAX_TURNS")
    [[ -n "$MODEL"     ]] && CMD+=(--model "$MODEL")
    CMD+=("$YOLO_CMD")
    CAP_NOTE="hard stop at \$$BUDGET_USD (Claude Code --max-budget-usd)"
    ;;
  cursor)
    command -v cursor-agent >/dev/null 2>&1 || die "'cursor-agent' CLI not on PATH."
    if [[ -n "$BUDGET_USD" ]]; then
      cat >&2 <<'WARN'
yolo-run: WARNING — Cursor CLI has NO per-run dollar cap. --budget-usd cannot be
          enforced on the cursor harness and is being IGNORED. Your only money
          backstop is account-level: set on-demand billing OFF, or a monthly
          spend limit in the Cursor dashboard, BEFORE this run. Use --max-hours
          as the per-run guard.
WARN
    fi
    [[ -n "$MAX_HOURS" ]] || die "cursor harness has no \$ cap — pass --max-hours as the per-run guard (and set an account spend limit)."
    CMD=("${TIMEOUT[@]}" cursor-agent -p --force)
    [[ -n "$MODEL" ]] && CMD+=(--model "$MODEL")
    CMD+=("$YOLO_CMD")
    CAP_NOTE="NO \$ cap (Cursor) — wall-clock ${MAX_HOURS}h + account spend limit only"
    ;;
  *)
    die "unknown harness: $HARNESS (claude | cursor)"
    ;;
esac

echo "yolo-run: harness=$HARNESS  cost-cap: $CAP_NOTE"
echo "yolo-run: launching → ${CMD[*]}"
exec "${CMD[@]}"
