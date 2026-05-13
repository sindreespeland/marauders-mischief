---
description: Back up with a note. From the meta-plan gate, backs up to meta-research; from the phase research gate, backs up to meta-plan iteration. Usage — /mar:revise meta-plan "<note>"
---

Back up one stage with a note. The middle option between `/mar:iterate <gate>` (refine in place) and `/mar:reject <gate>` (discard, no direction).

Two valid contexts (v0.5):

1. **From the meta-plan gate** (v0.3) → backs up to meta-research with the note, kicks off a targeted round N+1 of role-research.
2. **From the phase research gate** (v0.5) → backs up to meta-plan iteration with the note. Use when this phase's scope from meta-plan turns out wrong.

The argument shape is always `<target> "<note>"`. Target is **always `meta-plan`** — that's the gate you're backing up *to*. The current gate (where you invoke the command) is detected from session state.

Examples:
- At meta-plan gate: `/mar:revise meta-plan "the auth concern is overblown, drop it"` — backs up to meta-research with that direction.
- At phase research gate: `/mar:revise meta-plan "phase 2 should also include the validation module, not just the API layer"` — backs up to meta-plan with that direction.

## Step 1 — Parse

Split into `<target>` (must be `meta-plan`) and `<note>` (rest, trim quotes). If `<note>` is empty, error: "Revise requires a note — what's the direction? Use /mar:reject if you want no direction."

If `<target>` is anything other than `meta-plan`, error: "Only `meta-plan` is a valid revise target. Specify your back-up destination, not your current location."

## Step 2 — Resolve session and detect current gate

Run `bash ops/workflow/scripts/current-session.sh` to resolve id, then read `sessions/active/<id>/session.md`. Error if no session.

Detect the current gate by inspecting `current_stage` + `status`:

| current_stage | status | Mode |
|---|---|---|
| `meta-plan` | `awaiting-approval` | **Mode A: meta-plan-gate revise** (Step 3a) |
| `research-review` | `awaiting-approval` | **Mode B: phase-research-gate revise** (Step 3b) |
| anything else | any | refuse: "/mar:revise is only valid at the meta-plan or phase research gates." |

## Step 3a — Meta-plan-gate revise (v0.3 behavior)

Used when the user is reviewing a drafted meta-plan and wants to back up to meta-research.

Archive the meta-plan + sidecars (one timestamp sweep, same `<ts>` for grouping):
- `sessions/active/<id>/meta-plan.md` → `meta-plan.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-strategy.md` → `meta-plan-strategy.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-review.md` → `meta-plan-review.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-review-2.md` (if exists) → `meta-plan-review-2.md.rejected-<ts>`
- `sessions/active/<id>/meta-plan-revisions.md` (if exists) → `meta-plan-revisions.md.rejected-<ts>`

### Step 4 — Determine the meta-research round to kick off (Mode A continued)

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

End of Mode A flow.

## Step 3b — Phase-research-gate revise (v0.5 behavior)

Used when the user is reviewing a drafted phase research document and wants to back up to meta-plan iteration. The motivation is "this phase's scope from meta-plan turns out wrong."

Read the current phase id from session.md (`current_phase` field). Then:

1. **Archive the current phase's research** (and skeptic output if present):
   - `sessions/active/<id>/phases/<current_phase>/research.md` → `research.md.rejected-<ts>`
   - `sessions/active/<id>/phases/<current_phase>/research-skeptic.md` (if exists) → `research-skeptic.md.rejected-<ts>`
2. **Run the meta-plan-gate revise flow internally** — invoke the same logic as `/mar:iterate meta-plan "<note>"`:
   - Set `current_stage: meta-plan`, `status: in-progress` on session.md (temporarily — gate will set it back to `awaiting-approval`).
   - Archive existing meta-plan sidecars to `.iterated-<ts>` (matching `/mar:iterate meta-plan` semantics — they're stale once a new author pass runs).
   - Dispatch `meta-plan-author-agent` with `mode: iterate`, `additional_direction: <note>`.
   - Dispatch `meta-plan-skeptic-agent` round 1 against the updated plan.
   - If skeptic verdict is `request-changes`, enter the internal refine loop (per `/mar:plan` Step 6.2a.4); else fire the meta-plan gate.
3. **Log timeline**: `<ts> revise from phase-research (phase=<id>) — <note>`.

After the meta-plan gate approves (whenever the user gets there), the next `/mar:plan` invocation re-enters phase research for the current phase. If the meta-plan iterate rescoped phases (e.g. merged this one into another), the user adjusts `current_phase` to match before re-entering — or the orchestrator detects rescope and surfaces the change.

End of Mode B flow.

## Rules

- Revise is valid at **two** gates only: meta-plan, and phase research. From any other location, refuse with a clear pointer to `/mar:iterate <gate>` or `/mar:reject <gate>`.
- Revise **always** preserves the original artifacts as `.rejected-<ts>` (Mode A) or `.iterated-<ts>` (Mode B's meta-plan sidecars; the phase research is `.rejected-<ts>` because it's being abandoned, not re-iterated).
- Revise does NOT change session.md's `## Why` block in either mode — the goal hasn't changed, only the framing. (For goal changes, use `/mar:redirect`.)
- Mode A's iterate-cap soft hint applies (round 4+ surfaces the suggestion).
- Mode B does not cap independently — it routes through `/mar:iterate meta-plan` which has its own internal skeptic refine cap.

## Hard rules

- Mode A: meta-plan + sidecars MUST be archived before round dispatch.
- Mode A: `human-direction-<N>.md` MUST be written before role-agents dispatch.
- Mode B: phase research MUST be archived before re-entering meta-plan flow — otherwise the next `/mar:plan` would skip research at this phase.
- Mode B: the user is on the meta-plan gate after this command completes. They must approve there before re-entering phase research.
