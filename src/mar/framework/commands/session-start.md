---
description: Start a new development session. Interactive — picks size, kind, guidance, autonomy via AskUserQuestion.
---

You are starting a new development session. The goal is: $ARGUMENTS

## Step 0 — Parse optional flags out of $ARGUMENTS

Before treating $ARGUMENTS as the goal, parse these optional flags from anywhere in the string:

- `--kind <value>` — pre-selects the Kind answer (Step 1, Question 2). Valid values: `greenfield`, `new-feature`, `refactor`, `bug`, `infra-ops`. If invalid, error and stop.
- `--roles <comma-list>` — overrides the role roster derived from `kind`. Comma-separated names from: `product`, `domain`, `prior-art`, `ux`, `ops`, `skeptic`. Must include at least `skeptic` (skeptic always runs). Unknown role names error out.
- `--program <id>` — links this session to a program (the 4th tier). The session becomes a **slice-session** of that program. See Step 0p.
- `--autonomy <value>` — pre-selects the Autonomy answer (Step 1, Question 4) non-interactively. Valid values: `interactive`, `normal`, `streamlined`, `autonomous`. If invalid, error and stop. This is how the yolo driver (`/mar:program-yolo`) launches slices hands-off.

After parsing, strip the flag and its value from $ARGUMENTS. Treat whatever remains as the goal text.

If `--kind` was passed: skip Question 2 in Step 1; use the passed value.
If `--roles` was passed: skip the kind→roles mapping and use the passed list.
If `--program` was passed: run Step 0p before Step 1; it adjusts several defaults.
If `--autonomy` was passed: skip Question 4 in Step 1; use the passed value.

## Step 0p — Program linkage (only when `--program <id>` was passed)

A slice-session reads the program's spine and builds against it. The spine is
the externalized memory; this session is one fresh, amnesiac-but-sharp slice.

1. **Validate.** The dir `sessions/programs/active/<id>/` must exist and contain
   `charter.md`. If not, error: "No active program `<id>`. See `/mar:program-list`."
2. **Detect whether this is the walking skeleton slice.** Scan `sessions/active/*/`
   and `sessions/archive/*/` for any session whose `program:` frontmatter equals
   `<id>`. If none exists, **this is the skeleton slice** (first, single,
   sequential). Otherwise it's a thickening slice.
3. **Adjust defaults (the charter already did the heavy decomposition):**
   - **Roster is trimmed.** Do NOT use the full kind→roles roster — the charter
     already holds product/domain/prior-art/ux context. Default roster for a
     program-linked slice: `domain, skeptic` (the spine is injected as grounding
     instead of re-researched). The user may still widen via `--roles` for
     genuinely new territory the charter doesn't cover.
   - **Size defaults smaller.** Most slices are S/M — the program owns the big
     decomposition. Still ask Question 1, but recommend S/M and note the skeleton
     may warrant L if it spans many seams.
   - **Skeleton slice → strategy `tracer-bullet`.** Record this so Stage 2c's
     strategist defaults to it (see plan.md program grounding).
   - **Kind defaults `greenfield`** for the skeleton; thickening slices default
     `new-feature`. The user can override.
   - **Yolo programs run hands-off.** If the program's `charter.md` frontmatter
     has `autonomy: yolo`, this slice is part of a fully-autonomous build:
     default `--autonomy autonomous` (skip Question 4 — there is no human to ask)
     and skip Question 3 (guidance → `light`). The driver normally passes
     `--autonomy autonomous` explicitly anyway; this default covers a slice
     started directly against a yolo program. Record `program_autonomy: yolo` in
     the session timeline so downstream gates (plan/approve) treat drift as
     *park-not-halt* (see `plan.md` / `approve.md`).

## Step 0.5 — Precondition: one active session per working tree

A working tree holds **at most one active session**. Parallel sessions run in
**separate git worktrees**, not in the same checkout — sharing one working tree
means sharing one git index, so two concurrent `/mar:ship` runs corrupt each
other's branches and commits. The worktree is the unit of isolation.

Before creating anything, check whether a live session already occupies this tree:

1. Run `bash ops/workflow/scripts/current-session.sh`. If it exits non-zero (no
   pointer), the tree is free — continue to Step 1.
2. If it resolves to a session id, read `sessions/active/<id>/session.md` and look
   at its `status:`. A session counts as **active** when `status:` is
   `in-progress` or `awaiting-approval` **and** `last_activity:` is within the last
   2 hours. (Older than 2h, or status `paused` / `complete` / `archived`, means the
   tree is effectively free — an orphaned/finished session does not block; continue
   to Step 1.)
3. If an active session occupies this tree, **refuse and stop** — do not create a
   second session here:

   ```
   [session-start: a session is already active in this working tree]
   Active session: <id> (status: <status>).

   One active session per working tree. To run another session in parallel,
   create a dedicated lane (its own git worktree) and start the session there:

     git worktree add ../<branch> -b <branch>     # or `cwt <branch>` if available
     cd ../<branch>
     /mar:session-start "<goal>"

   To work in *this* tree instead, finish or pause the active session first
   (/mar:stop pauses it).
   ```

## Step 1 — Collect configuration via AskUserQuestion

Do NOT ask via free-text. Use the AskUserQuestion tool with the questions below (batched in parallel where the options are independent).

### Question 1 — Size

- Options:
  - `S` — bug fix or isolated refactor (~½ day)
  - `M` — feature in one service (1–2 days)
  - `L` — cross-cutting or new subsystem (2–5 days)
  - `XL` — new service or major rewrite (>1 week)
- When in doubt, size down — upgrading via `/mar:redirect` mid-session is cheaper than paying meta-plan overhead on work that turns out small.
- For trivially small edits (typo, config tweak, <30 min), don't open a session at all — edit directly and commit.

### Question 2 — Kind (skip if `--kind` was passed in Step 0)

Determines which role-research agents run in Stage 2a (L/XL only). Has no behavioral effect on S/M sessions, but is still stored on the session for reference.

- Options (4 shown; `infra-ops` available via Other):
  - `new-feature` — extension of existing functionality
  - `greenfield` — new application or subsystem (no codebase yet, or near-empty)
  - `refactor` — internal restructure with no user-visible behavior change
  - `bug` — fix existing broken behavior
- Also via Other: `infra-ops` — deploy / observability / on-call work.

### Step 1b — Derive the role roster from Kind

After Question 2 (or from `--kind` in Step 0), compute the roster used at Stage 2a:

| Kind | Roles |
|---|---|
| `greenfield` | `product, domain, prior-art, ux, ops, skeptic` |
| `new-feature` | `product, domain, prior-art, ux, skeptic` |
| `refactor` | `domain, prior-art, skeptic` |
| `bug` | `domain, skeptic` |
| `infra-ops` | `domain, ops, prior-art, skeptic` |

If `--roles` was passed in Step 0, use that list verbatim instead.

If `--program` was passed (and not `--roles`), use the **trimmed program roster**
from Step 0p (`domain, skeptic` by default) — not the kind→roles mapping. The
spine is injected as grounding, so re-researching settled territory is waste
(and risks F3: re-deciding what the charter already decided).

Skeptic is mandatory in every roster — if a `--roles` override omits it, append `skeptic` automatically and log a one-line note to the session timeline.

Store the resulting roster as a comma-separated string (no spaces) for `{{ROLES}}` in the session.md template.

### Question 3 — Guidance mode

- Options:
  - `light` — few questions, more assumptions
  - `normal` — balanced
  - `deep` — more questions for uncertain terrain

### Question 4 — Autonomy (skip if `--autonomy` was passed in Step 0, or the linked program is yolo)

Controls which gates pause for human input across the whole loop. See `ops/workflow/README.md` for the full gate matrix.

- Options:
  - `interactive` — pauses at: phase-level research review, meta-research briefing (L/XL), meta-plan, each phase-plan, between phases (L/XL), integrate. Maximum hand-holding.
  - `normal` — pauses at: meta-research briefing (L/XL), meta-plan, each phase-plan, between phases (L/XL), integrate.
  - `streamlined` — pauses at: meta-research briefing (L/XL — only if briefing has tensions or open questions), meta-plan, each phase-plan, integrate. No between-phase ack.
  - `autonomous` — fully hands-off after this command. Auto-passes meta-research, meta-plan, every phase-plan, integrate. Only stops on always-on safeguards (manual step, scope violation, review-wall, tester-fail-cap, unresolved `[QUESTION]` on synthesis or plan, secret-file write).

## Step 2 — Collect session description (required, all modes)

Prompt the user with plain text (NOT AskUserQuestion):

> One paragraph (3–5 sentences). The research agents work from this — say
> enough so they don't have to guess, but stop before you start designing.
>
> Cover:
>   • Outcome — what does success look like for the user?
>   • Drivers — what's pushing this now (deadline, complaint, opportunity)?
>   • Constraint or non-goal — one thing this work must (not) do.
>
> Skip anything that's already in .brain/CONTEXT.md. Skip implementation
> ideas — the agents will surface those.
>
> This is your only direct input in autonomous mode. In other modes you
> can /mar:redirect with a sharpened version if the first pass goes sideways.

Requirements:
- Non-empty. If empty or `skip`, re-prompt: "Required. A goal slug is not enough context for the research agents — add 3–5 sentences covering outcome, drivers, and one constraint."
- No upper bound — but if the user goes past ~12 sentences, gently nudge: "This is more than the research agents need. Consider trimming — anything design-shaped will land in the meta-plan stage."

Store the reply verbatim for use in Step 4 (substituted as `{{DESCRIPTION}}`).

## Step 3 — Create session

1. Compute session id: `YYYY-MM-DD-<goal-slug>` where goal-slug is a 2–4-word kebab from the goal.
2. If a session with the same id exists under `sessions/active/`, suffix `-2`, `-3`, etc. until the id is unique. (Sequential sessions over time in one tree, or sessions on other branches, can share the `sessions/active/` namespace — the precondition in Step 0.5 keeps only one *active* at a time per tree.)
3. Create dir: `sessions/active/<session-id>/`
4. Read `ops/workflow/templates/session.md.template`. Substitute placeholders:
   - `{{SESSION_ID}}` — computed id
   - `{{GOAL}}` — goal slug (≤80 chars summary of $ARGUMENTS)
   - `{{SIZE}}` — from Question 1
   - `{{KIND}}` — from Question 2 or `--kind`
   - `{{ROLES}}` — comma-separated roster derived in Step 1b (e.g. `product,domain,prior-art,ux,ops,skeptic`)
   - `{{GUIDANCE}}` — from Question 3
   - `{{AUTONOMY}}` — from Question 4
   - `{{STARTED}}` — current timestamp ISO8601
   - `{{DESCRIPTION}}` — the paragraph from Step 2
   - `{{PROGRAM}}` — the program id from `--program`, or `none` if unlinked

   Write to `sessions/active/<session-id>/session.md`.
5. Create `phases/` subdir.
6. **Program grounding (only when `--program` was passed) — the read-path.**
   Materialize `sessions/active/<session-id>/program-context.md` from the spine,
   so this fresh slice is grounded without re-deriving. Include:
   - The charter's `## Read this first` (outcome, subsystems, skeleton, build sequence)
   - `nfr-invariants.md` in full (the production bar this slice must meet)
   - The contracts this slice touches. Start (prototype, §13/§16 of the design):
     inject the contracts for the seams this slice's subsystems own/consume per
     the charter subsystem map. If unclear, inject all `ratified` contracts +
     any `draft` contract the build sequence ties to this slice.
   - A one-line note: "These are DECIDED inputs to build consistent with — not to
     relitigate. If you must diverge, that's an upward spine-change proposal
     (surfaced at planning), not a silent local choice." (F3-safe framing.)
   Also append to the session timeline: `<ts> linked to program <id> (skeleton slice | thickening slice)`.
7. Run `bash ops/workflow/scripts/set-session.sh <session-id>` to write this tree's session pointer (`.claude/.current-session`, gitignored). The pointer is the per-tree lock the Step 0.5 precondition reads.

## Step 4 — Report

Output:
```
Session created: <session-id>
  size: <size>
  kind: <kind>
  roles: <comma-list> (Stage 2a roster — L/XL only)
  guidance: <mode>
  autonomy: <interactive|normal|streamlined|autonomous>
  program: <id> (<skeleton slice | thickening slice>)   ← only if --program

Next: /mar:plan
```

When linked to a program, also print: "Grounded from spine: program-context.md
(charter + NFR bar + <K> contracts). Meta-research will run only for territory
the charter doesn't already cover."

Do not proceed past `/mar:session-start`. The user runs `/mar:plan` next.

## Rules

- Do NOT prompt for budget — v2 dropped budget tracking.
- Sessions run repo-wide. The plan's Scope section + scope hook fences edits to plan-declared paths; no session-level "service" binding.
- Do NOT create GitHub repos or git submodules. Repo-level setup (git init, gh auth, origin remote) is the user's responsibility.
- One active session per working tree (Step 0.5). To run sessions in parallel, each goes in its own git worktree — not two in the same checkout. Refuse to start a second active session in an occupied tree; don't try to juggle two in one working tree.
- Do NOT refuse `autonomous` mode based on repo state — autonomous mode works against local files in v0.1+, and against the repo's gh origin in v0.4+.
