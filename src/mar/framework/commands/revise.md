---
description: Back up from the meta-plan gate to meta-research with a note. Discards plan + sidecars, kicks off targeted round N+1 of role-research. Usage — /mar:revise meta-plan "<note>"
---

Back up from the meta-plan gate to meta-research. Distinct from `/mar:iterate meta-plan` (which only re-runs the author with a note — same synthesis) and `/mar:redirect` (which restarts from scratch with a new direction). Revise is the middle option: the framing is roughly right, but the research is missing context the plan revealed.

Arguments: `$ARGUMENTS` — expected format `meta-plan "<note>"`. The `<note>` is required; it becomes the user-direction input to the next round of role-research.

## Valid scope (v0.3)

`revise` is valid only at the **meta-plan gate**. To back up from other gates, use the appropriate gate-specific command:
- At meta-research gate: use `/mar:iterate meta-research "<note>"` directly.
- At plan gate (Stage 2c): use `/mar:reject plan` then `/mar:iterate research "<note>"`.

If invoked from a different gate, error: "/mar:revise is only valid at the meta-plan gate (v0.3). For other gates, use /mar:iterate <gate> or /mar:reject <gate>."

## Step 1 — Parse

Split into `<gate>` (must be `meta-plan` in v0.3) and `<note>` (rest, trim quotes). If `<note>` is empty, error: "Revise requires a note — what's the direction for re-research? Use /mar:reject meta-plan if you want no direction."

## Step 2 — Resolve session and validate

Run `bash ops/workflow/scripts/current-session.sh` to resolve id, then read `sessions/active/<id>/session.md`. Error if no session.

Validate gate state:
- `status` must be `awaiting-approval`
- `current_stage` must be `meta-plan`
- `meta-plan.md` must exist on disk

If preconditions fail, refuse with the specific reason.

## Step 3 — Archive the meta-plan + sidecars

Move these files (in one atomic sweep) to `.rejected-<timestamp>` suffixes:
- `sessions/active/<id>/meta-plan.md` → `meta-plan.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-strategy.md` → `meta-plan-strategy.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-review.md` → `meta-plan-review.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-review-2.md` (if exists) → `meta-plan-review-2.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-revisions.md` (if exists) → `meta-plan-revisions.md.rejected-<ts>`

Use the same timestamp across all files in this sweep so a future investigator can group them.

## Step 4 — Determine the meta-research round to kick off

Read `sessions/active/<id>/meta-research/`. Find the highest existing `briefing-<N>.md`. The new round will be `N+1`.

Write the user's note to `meta-research/human-direction-<N>.md` (note: this is keyed by the *current* round number, matching the existing iterate convention — it's the direction the user gave *after* reviewing round N's briefing).

## Step 5 — Decide which roles to re-dispatch

Read `meta-research/briefing-<N>.md` for its "Roles that need a round 2" section. If `<note>` explicitly names roles (e.g. "deeper on prior-art and ops"), use those names. Otherwise use the briefing's flagged list.

Skeptic always re-runs in any subsequent round.

If no roles are flagged AND `<note>` doesn't name any, default to re-running all roles in the active roster (from session.md's `roles:` field) — the user's note is broad enough to warrant a full re-run.

## Step 6 — Dispatch round N+1

This mirrors `/mar:iterate meta-research`'s round-N+1 dispatch (see iterate.md). In one assistant turn, dispatch the chosen non-skeptic roles in parallel via Task:

For each role-agent: pass `round: N+1`, `additional_direction: <note>`, `prior_output_path: meta-research/round-<N>/<role>.md` if a prior output exists.

After the parallel wave completes, dispatch `skeptic-research-agent` with `round: N+1`, `additional_direction: <note>`, and `other_role_outputs` pointing at the new round files (plus prior-round files for roles that didn't re-run).

Finally dispatch `meta-research-orchestrator-agent` with `mode: briefing`, `round: N+1` → writes `meta-research/briefing-<N+1>.md`.

## Step 7 — Update session state and surface the gate

Update session.md:
- `current_stage: meta-research`
- `status: awaiting-approval`
- timeline: `<ts> revise meta-plan — <note> (round=<N+1>)`

Surface the mid-research gate (same format as `/mar:plan` Step 4a.gate). The user can:
- `/mar:approve meta-research` → orchestrator runs final-synthesis; user must then run `/mar:plan` to draft the new meta-plan (via the strategist → author → skeptic flow).
- `/mar:iterate meta-research "<dir>"` → another round.
- `/mar:reject meta-research` → discards all rounds, restart from scratch (the original meta-plan is already archived from Step 3).

Iterate cap is shared with `/mar:iterate meta-research` — round 4+ triggers the soft hint.

## Rules

- Revise is valid **only** at the meta-plan gate. Reject elsewhere is a clearer match for "back up one stage."
- Revise **always** preserves the original meta-plan as `.rejected-<ts>` — never deletes.
- Revise feeds the note into role-research, not into the future plan. The new plan will be drafted from the updated synthesis after the meta-research gate is approved.
- Revise does NOT change session.md's `## Why` block — the goal hasn't changed, only the framing of the research. (For goal changes, use `/mar:redirect`.)
- Round-2 (or N+1) dispatches are subject to the existing iterate-cap soft hint (>3 rounds surface the suggestion).

## Hard rules

- The meta-plan.md and its sidecars MUST be archived before round dispatch — otherwise the next /mar:plan invocation would see them and skip meta-research entirely.
- The `human-direction-<N>.md` file MUST be written before role-agents dispatch, so it's part of the audit trail.
