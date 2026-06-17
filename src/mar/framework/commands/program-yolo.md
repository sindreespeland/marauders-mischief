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

## Cost cap — the hard dollar stop lives at launch, not here

A running session can't meter its own spend on either harness, so the **real
money cap is set when the headless process is launched** — not by this command.
Use the launcher to get a true "stop at $N" overnight run:

```
bash ops/workflow/scripts/yolo-run.sh <prd-file> --budget-usd 100 --max-hours 8
```

- **Claude Code** — `--budget-usd` maps to `claude -p --max-budget-usd`, a genuine
  hard stop: when cumulative API spend hits the limit the whole run ends. This is
  the simple "stop at $100" you want. (Requires API-key auth; subscriber auth
  can't use it. Set a workspace spend limit in the console as a second backstop.)
- **Cursor CLI** — has **no per-run dollar cap** and emits no cost in its output,
  so a $-per-run stop is **not enforceable**. The launcher refuses to fake it: on
  the `cursor` harness it enforces only the wall-clock `--max-hours`, and your
  money backstop must be account-level (on-demand billing **OFF**, or a monthly
  dashboard spend limit) set *before* the run.

The in-band `--budget hours=H` / `--budget slices=N` flags below are the
*graceful* layer — the driver halts at a clean slice boundary — beneath the hard
process cap. They are the only per-run levers that work identically on both
harnesses.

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
- **`--budget <spec>`** (optional, in-band graceful caps the driver enforces at a
  slice boundary). Comma-separated keys:
  - `hours=H` — wall-clock: record the start time on first entry; once `H` hours
    have elapsed, halt at the next slice boundary (do not start a new slice).
  - `slices=N` — same as `--max-slices N` (alias; if both given, the smaller wins).
  These are *graceful in-band* stops — they halt cleanly between slices. They do
  **not** cap dollars; the hard $ stop is the launch flag (see "Cost cap" above).
  Record the active `--budget` into the spine so a resumed run keeps the same caps.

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

6. **Budget / cap check (at the slice boundary).** Before starting the next
   slice, halt to Step 3 if any in-band cap is reached:
   - `--max-slices N` (or `--budget slices=N`) — that many slices attempted.
   - `--budget hours=H` — `H` hours elapsed since the run's recorded start.
   These are the graceful stops. The hard dollar cap is enforced *outside* this
   loop by the launch flag (`--max-budget-usd` via `yolo-run.sh`); if it trips,
   the whole process exits mid-slice — that's expected and the run is resumable
   (`/mar:program-yolo <prd-file>` picks up from spine state).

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

- **Budget / cap reached** (`--budget hours=`/`slices=` or `--max-slices`) → halt
  cleanly; the build is incomplete but the spine is consistent. Report how many
  slices remain and that re-running `/mar:program-yolo <prd-file>` (with a fresh
  budget) resumes. (A hard `--max-budget-usd` trip is a *process* exit handled by
  the harness, not this branch — same resume story.)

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
