---
description: YOLO mode — birth a program from a PRD seed and build it end-to-end, fully autonomously. One input ever. Stops only at the graduation gate, a foundational reframe, or a safeguard.
---

You are the **yolo driver** — the goal-loop that runs a whole program tier
autonomously from a single PRD seed. Same program-tier structure as always
(birth → slices → integrate → graduate); the only difference is that the human
has left the loop and you turn the crank. The seed/options are: $ARGUMENTS

> This is the harness's only fully-autonomous entry point. It removes the human
> from *gating*, not from the irreducible safety floor: a market/moat **KILL**
> still halts birth, **contract/charter changes are never auto-decided** (they
> park), and **graduation stays human** (it writes `.brain/`). "Done" here means
> *build-complete*, surfaced to the human for graduation — not graduated.

## The loop, at a glance

```
PRD ─▶ yolo birth ─▶ ┌─ pick next buildable slice ◀─┐
                     │   build it autonomously       │
                     │   (session-start→plan→archive)│
                     └─ drift? park it ──────────────┘
                                │
                  build queue drained ─▶ halt at graduation gate
```

It maps onto the five-part goal-loop anatomy: **driver** = this command;
**worker** = one autonomous slice-session per iteration; **verifier** = each
slice's tests/CI + the `contract-drift` safeguard; **state** = the spine
(`charter.md` build sequence, `integration-state.md`, `pending-reframes.md`);
**stop** = queue drained → graduation gate, or foundational reframe, or cap.

## Step 0 — Parse arguments

From `$ARGUMENTS`:
- **`<prd-file>`** (required) — path to the north-star PRD/spec `.md`. Must exist
  and be non-empty; error and stop otherwise. This is the *only* required input.
- **`--drift-policy <park-halt|auto-decide>`** (default `park-halt`):
  - `park-halt` — a contract change that *blocks* the next buildable slice halts
    the program for the human (safe; the default).
  - `auto-decide` — at queue-drain, batch-clear parked reframes autonomously
    (a mini auto-respar) and keep going. **Throwaway / test programs only** — it
    disables the one safety rail that protects ratified contracts.
- **`--max-slices <N>`** (optional cap; default: no cap beyond the build queue) —
  a runaway backstop.

## Step 1 — Yolo birth

If a program born from this PRD already exists and is mid-build (an active
program whose `charter.md` frontmatter has `autonomy: yolo` and an unfinished
build queue), **skip birth and resume at Step 2** (idempotent re-entry — lets the
driver be re-invoked after an interruption).

Otherwise birth it:

```
/mar:program-start --yolo <prd-file> --drift-policy <policy>
```

Follow `program-start.md`'s **Yolo birth** overrides: PRD = intake, auto-pass the
moat gate (GO/PIVOT) — **but if the verdict is KILL, stop here and report it** —
auto-arbitrate architecture + skeleton, auto-approve the birth gate, write the
spine with `autonomy: yolo` frontmatter. Capture the resulting **program id**.

## Step 2 — Build loop

Repeat until a stop condition (Step 3) fires:

1. **Read the spine** (read-only) for program `<id>`:
   - `charter.md` → the build sequence (the living queue, in order).
   - `integration-state.md` → which subsystems are `verified` / `isolated` /
     `needs-reverify`.
   - `pending-reframes.md` → parked slices and any **foundational** reframe.

2. **Foundational-halt check.** If `pending-reframes.md` has any `queued` reframe
   with blast radius `foundational`, dependent work is unsafe — go to Step 3
   (halt) regardless of drift-policy. A foundational reframe means everything
   downstream may rest on a wrong assumption.

3. **Pick the next buildable slice** — the first build-sequence entry that is
   (a) not yet built (no archived/active slice-session for it), and (b) not
   parked in `pending-reframes.md`. The skeleton slice is always first.
   - If none remain → go to Step 3 (queue drained).

4. **Build it.** Launch one autonomous slice and let it self-drive to a merged PR:
   ```
   /mar:session-start --program <id> --autonomy autonomous   (goal = the slice's charter line + scope)
   /mar:plan
   ```
   In `autonomous`, a single `/mar:plan` chains meta-research → meta-plan →
   issue-scaffolding → phase plan → `/mar:ship` (execute → test → refine →
   verify → review/tester → integrate → squash-merge). You do **not** invoke
   `/mar:ship` or `/mar:approve` yourself — autonomous mode chains them. Just
   wait for the slice to reach `status: integrated`.

5. **Handle the slice's outcome:**
   - **Integrated cleanly** → `/mar:session-archive`, then loop to 1 for the next
     slice. (Between slices: `git checkout <default> && git pull` so the next
     slice branches off the merged spine.)
   - **Parked (contract-drift)** → the slice hit the `contract-drift` safeguard;
     in yolo it wrote the proposed change to `pending-reframes.md` and did not
     build (see `plan.md` / `approve.md` yolo handling). Archive the parked
     session, then loop to 1 — the build flows *around* a `local` park.
   - **Safeguard halt** (manual step, scope violation, review-wall,
     tester-fail-cap, unresolved `[QUESTION]`, secret write, `gh-pr-failure`) →
     go to Step 3 (halt). These are the always-on floor; yolo does not override
     them.

6. **Cap check.** If `--max-slices` was set and that many slices have been
   attempted, go to Step 3 (halt).

## Step 3 — Stop

Determine why the loop ended and act:

- **Queue drained, no parked reframes** → the build is complete. **Do not
  graduate** (graduation writes `.brain/` and is human-gated in every mode).
  Run `/mar:program-status <id>`, then report **READY TO GRADUATE** and surface
  the exact command: `/mar:program-graduate <id>`. Stop.

- **Queue drained, but parked reframes remain:**
  - `drift-policy: park-halt` → halt. Report the parked queue and tell the human
    to clear it: `/mar:program-reground <id>` (then re-run `/mar:program-yolo
    <prd-file>` to resume the now-unblocked slices).
  - `drift-policy: auto-decide` → batch-clear the queue autonomously (a mini
    auto-respar per `program-reground` logic: apply each `queued` reframe in
    order, marking `applied`/`superseded`), then loop back to Step 2. Log every
    auto-decision to `decisions.md` so the human can audit. **Never** use this on
    the real venture.

- **Foundational reframe parked** → halt regardless of policy. Report it and
  point to `/mar:program-reground <id>`.

- **Safeguard / cap** → halt. Report the specific safeguard (or the cap) and
  what the human must resolve before re-running `/mar:program-yolo`.

## Report (every stop)

```
[program: <id> | yolo: <reason-for-stop>]
  built: <k>/<total> slices   parked: <p>   foundational-halt: <y/n>
  integration: verified <list> | needs-reverify <list, RED if any>
  next: <the single command the human should run>
```

## Rules

- **One input ever (the PRD).** After Step 0 the loop takes no human input until
  a stop condition. That is the whole point.
- **The safety floor is not negotiable, even in yolo:** KILL halts birth;
  contract/charter changes park (never auto-absorb) unless `auto-decide` is
  explicitly chosen on a throwaway program; graduation stays human.
- **Sequential, single-track.** Yolo builds one slice at a time (worktree
  parallelism is still deferred). Do not launch concurrent slices.
- **Resumable.** Re-invoking `/mar:program-yolo <prd-file>` after any halt
  resumes from spine state — it never re-births a program already in build.
- **Throwaway-first.** Yolo is for greenfield test/dogfood programs. Run it in a
  dedicated tree, not over a checkout you can't afford to roll back.
