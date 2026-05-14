---
description: Run execute → test → refine → simplify → re-test → pre-PR verify → review-agent + tester-agent (Stage 5). Pauses at integrate gate.
---

Kick off the v2 build pipeline for the current phase. Sequential build loop, then parallel review + tester at Stage 5. Step 1 runs review-agent and tester-agent in **local-file mode** — they write to artifact files, not GitHub. Step 2 swaps the backend to PR comments.

## Step 1 — Preconditions

1. Run `bash ops/workflow/scripts/current-session.sh`. Error if it exits non-zero.
2. Read session.md. Error if `status` ≠ one of {`in-progress`, `awaiting-approval`}.
3. Read the current phase's plan.md. Error if plan gate not passed (timeline contains `<ts> plan approved` or equivalent).
4. Confirm `phases/<id>/issue-body.md` exists (derived at plan gate). If missing, error: "issue body not derived — run /mar:plan to regenerate".
5. **Credentials gate** (hard-blocking, session-level):
   ```bash
   python3 ops/workflow/scripts/check-credentials.py --session <id> --json
   ```
   - Exit 0: all declared credentials present. Continue to Step 2.
   - Exit 1: parse the JSON `missing` array. For each missing credential, surface via `AskUserQuestion`:
     ```
     Missing: <NAME> (scope=<global|project>)
       location: <path>
       setup:    <one-liner from meta-plan>

     Options:
       I've set it now — re-check
       Abort the session
     ```
     Loop until either all-present (continue) or user aborts (`status: paused`, `last_activity: now`, stop).
   - The script verifies presence-by-name only, never reads values. If the session has `## Credentials` set to `none`, the gate trivially passes.

If any precondition fails, state the reason and stop.

## Step 2 — Build loop (per-step execute, then sequential build stages)

For sizes S / M / L / XL, the build loop runs:

1. **Step-by-step execute** (v7) — one fresh `execute-step-agent` dispatch per declared build step.
2. **Sequential build stages** — test → refine → simplify → re-test → pre-PR verify. Each is a fresh sub-agent.

### Step 2.1 — Per-step execute (v7)

Read `phases/<phase-id>/plan.md` and parse its `## Build steps` section. You'll get N step descriptions.

For each step in order (step_index from 1 to N):

```
iteration = 0
CAP = 3

while iteration < CAP:
  Print breadcrumb:
    [session: <id> | phase: <phase-id> | step <N>/<total>: <step name> | iteration <iteration+1>]

  Update session.md: current_stage: execute, last_activity: now.

  Dispatch execute-step-agent via Task with:
    - session_id, phase_id, plan_path
    - step_index (this loop's value)
    - step_description (the plan's "### Step N" block, verbatim)
    - prior_summaries = [build-steps/step-1-summary.md, ..., build-steps/step-(N-1)-summary.md]
    - failure_context (only on iteration > 0 — see below)

  Wait for the agent to return.

  Read the agent's return status:
    - status: paused (manual step) → surface, stop the whole /mar:ship run
    - status: replan-needed → surface options (see "Replan-needed handling" below), stop
    - status: complete → continue to verify check

  Verify check:
    Parse the step description for an optional "Verify:" line.
    If absent: break (advance to next step).
    If present:
      Run the declared verify command via Bash.
      Parse acceptance criterion against output.
      If pass:
        Append "## Verify result" → "pass" + output snippet to step-N-summary.md.
        break (advance to next step).
      If fail:
        iteration += 1
        if iteration == CAP:
          Fire `execute-step-wall hit` safeguard. See "Safeguards" at bottom.
          Stop the /mar:ship run.
        else:
          Construct failure_context with:
            - prior step-N-summary.md path
            - verify command + output (truncated to ~50 lines)
            - one-line "what didn't pass"
          Continue the while loop (re-dispatch execute-step-agent with failure_context).
```

After all N steps complete (the for-loop exits without an early-stop), advance to Step 2.2.

#### Replan-needed handling (mid-step)

If any step returns `status: replan-needed`, halt the build loop and surface:

```
[session: <id> | phase: <phase-id> | step <N>: replan-needed]
The execute-step-agent flagged that the build steps may be wrong.
Step <N>'s reason: <agent's reason>
Proposed delta: <agent's proposed-delta>

Options:
  /mar:iterate plan "<note about what's wrong>"
       → back up to plan gate; phase-plan-author re-decomposes Build steps
  /mar:revise research "<note>"
       → back up further if research missed context
  /mar:revise meta-plan "<note>"
       → back up further still if phase scope from meta-plan was wrong
  /mar:reject plan
       → discard plan, start over
```

Update session.md: `current_stage: plan`, `status: awaiting-approval`. Do NOT continue to Step 2.2.

### Step 2.2 — Sequential build stages (test → refine → simplify → verify)

After all build steps complete, run the build stages. The **test stage is v8 multi-kind**: test-strategist plans which test kinds apply, dispatches per-kind specialist runners in parallel, then aggregates verdicts.

| Stage | Agent(s) | When |
|---|---|---|
| test-plan | test-strategist (plan mode) | always |
| test-run | per-kind runners (parallel wave) | always, after test-plan |
| test-aggregate | test-strategist (aggregate mode) | always, after wave returns |
| refine | refine-agent | only if aggregate verdict = fail (≤2 cycles) |
| simplify-author | simplify-author-agent | size ≥ M |
| simplify-skeptic | simplify-skeptic-agent | always after author (≤1 refine round) |
| simplify-retest | per-kind runners (targeted wave) | only if author's `re_test_kinds` is non-empty |
| pre-PR verify | verify-agent | always |

For each stage:
1. Print breadcrumb:
   ```
   [session: <id> | phase: <phase-id> | stage: <prev> → <stage>]
   ```
2. Update `session.md`: `current_stage: <stage>`, `last_activity: now`.
3. Dispatch the agent(s) with `session_id`, `phase_id`, `plan_path`, plus stage-specific paths. Include `phases/<phase-id>/build-steps/` as input so the agent can see what each step delivered.

#### test-plan stage

Dispatch `test-strategist-agent` in **plan mode**:
- inputs: session_id, phase_id, plan_path, build_steps_dir, mode=`plan`
- output: `phases/<phase-id>/test-plan.md`

When complete, parse `test-plan.md`'s `## Kinds applicable` section to enumerate the kinds the strategist declared. Each applicable kind has its own `### Kind: <name>` block — these become the inputs to the per-kind runners.

If no kinds are applicable (rare — strategist declared everything `n/a`) → log `[session: <id> | phase: <phase-id> | test-plan: no kinds applicable]`, write a trivial pass aggregate, skip to simplify/verify.

#### test-run stage (wave-1 parallel dispatch)

In a **single message**, dispatch ALL applicable runners in parallel via multiple Task tool calls:

| Kind declared in test-plan | Runner agent |
|---|---|
| `unit` (includes types, lint) | `test-runner-unit` |
| `eval` | `test-runner-eval` |
| `agent-flow` | `test-runner-agent-flow` |
| `browser` | `test-runner-browser` |
| `perf` | `test-runner-perf` |

Each runner gets: session_id, phase_id, plan_path, test_plan_path, plus `prior_failure_context` on retry.

Wait for the full wave to return. Collect each runner's return value (`{status, kind, verdict, failure_count, fix_targets, report_path}`).

If any runner returns `status: paused` (missing dep, port collision, browser tooling not installed, etc.):
- Surface the pause reason + install/setup hint to user.
- Stop the /mar:ship run with `status: paused` in session.md. The user resolves the dep, then resumes.

#### test-aggregate stage

Dispatch `test-strategist-agent` in **aggregate mode**:
- inputs: session_id, phase_id, plan_path, test_plan_path, mode=`aggregate`, per-kind report paths from the wave
- output: `phases/<phase-id>/test-report.md`

Read the aggregate's verdict:
- `pass` → advance to simplify (size ≥ M) or pre-PR verify
- `fail` → dispatch refine-agent

#### Refine on test-fail

Dispatch `refine-agent`:
- inputs: session_id, phase_id, plan_path, round=N, sources=[test_report_path, test_plan_path]
- The strategist's `test-plan.md` carries per-kind fix-target globs; refine reads them before patching. Per-kind runner reports also carry their own fix-target suggestions.

When refine returns `complete`, re-dispatch the test stage (test-plan → test-run → test-aggregate). Cap: **2 refine cycles** in the build loop.

If 2 cycles exhausted with verdict still `fail`:
- Pause with `{reason: stuck, recommend: replan}`.
- Surface to user with the most recent test-report.md + the kinds still failing.

#### Simplify stage (v9 — author + skeptic + targeted re-test + revert-on-regression)

Only runs when phase size ≥ M (S/M sessions skip simplify and go straight to pre-PR verify).

##### simplify-author (round 1)

Dispatch `simplify-author-agent`:
- inputs: session_id, phase_id, plan_path, test_plan_path
- author creates a checkpoint commit (`chore(simplify): checkpoint pre-edit phase=<phase-id>`) BEFORE any edits.
- output: `phases/<phase-id>/simplify-report.md` + applied edits in the working tree

Read return value: `{status, checkpoint_sha, applied_count, flagged_count, re_test_kinds, surfaces_untouched_count, report_path}`.

If `applied_count == 0`: skip skeptic + re-test, advance to pre-PR verify.

##### simplify-skeptic (round 1)

Dispatch `simplify-skeptic-agent`:
- inputs: session_id, phase_id, plan_path, test_plan_path, simplify_report_path, checkpoint_sha
- skeptic appends a `## Skeptic review (round 1)` section to `simplify-report.md`.

Read return value: `{verdict, blocker_count, must_fix_count, nit_count}`.

- `verdict: approve` → advance to simplify-retest (or pre-PR verify if `re_test_kinds: []`).
- `verdict: request-changes` → dispatch simplify-author round 2.

##### simplify-author (round 2 — only if skeptic round 1 = request-changes)

Re-dispatch `simplify-author-agent` with the skeptic's comments:
- inputs: same as round 1, plus `prior_skeptic_comments_path = simplify-report.md`
- author addresses `[blocker]` and `[must-fix]` comments. Reuses the same `checkpoint_sha` (does `git reset --soft <sha>` and re-edits).

Then re-dispatch `simplify-skeptic-agent` (round 2).

- `verdict: approve` → advance to simplify-retest.
- `verdict: request-changes` after round 2 → **revert and skip simplify entirely**:
  ```bash
  git reset --hard <checkpoint_sha>~1
  ```
  Append `simplify: rejected-by-skeptic (round 2 still has blockers)` to `phases/<phase-id>/summary.md`. Advance to pre-PR verify. Do not bounce to refine — simplify is a polish pass, not a contract gate.

##### simplify-retest (targeted)

If author returned `re_test_kinds: []` → skip this step. Advance to pre-PR verify.

Otherwise, dispatch ONLY the per-kind runners named in `re_test_kinds`, in parallel (single message, multiple Task calls). Same wave-1 pattern as the main test stage:

```
For each kind in re_test_kinds:
  dispatch test-runner-<kind> with session_id, phase_id, plan_path, test_plan_path
```

Wait for the wave. Read each runner's `{verdict, failure_count, fix_targets, report_path}`.

- All runners `verdict: pass` → advance to pre-PR verify.
- Any runner `verdict: fail` → **revert simplify and skip**:
  ```bash
  git reset --hard <checkpoint_sha>~1
  ```
  Append `simplify: skipped-due-to-regression (kind=<failing-kind>)` to `phases/<phase-id>/summary.md`. Advance to pre-PR verify. **Do not dispatch refine-agent on simplify's re-test failures** — refine patches forward; the right move is to drop simplify's diff and continue with the pre-simplify state.

#### Verify stage

Dispatch `verify-agent`:
- `status: complete` → advance to Stage 5
- `status: paused` (manual step) → surface, stop
- `status: replan-needed` → surface, stop
- `status: fail` → bounce to refine-agent with verification.md as input (2-cycle cap)

If verify reports `fail` after refine cycles exhausted, pause with `{reason: stuck, recommend: replan}`.

## Step 3 — Stage 5: review-agent + tester-agent (parallel, iterative)

Once pre-PR verify passes, dispatch review-agent and tester-agent **in parallel** (single message, two Task tool calls).

```
[session: <id> | phase: <phase-id> | stage: verify → review+tester (round 1)]
```

### Dispatch (round N)

- **review-agent**:
  - inputs: session_id, phase_id, plan_path, deviations_path, mode=`local`, round=N
  - output: `phases/<id>/review-comments.md` (new round overwrites prior — round N+1 references prior comments by reading the prior file before overwriting)
- **tester-agent**:
  - inputs: session_id, phase_id, plan_path, mode=`local`, round=N
  - output: `phases/<id>/tester-report.md`

### Aggregation

When both return:

- review verdict = `approve` AND tester verdict = `pass` → advance to Step 4 (integrate gate).
- review verdict = `request-changes` OR tester verdict = `fail` → dispatch refine-agent (Step 3a).

### Step 3a — Refine within Stage 5

Print breadcrumb:
```
[session: <id> | phase: <phase-id> | stage: review+tester → refine (round N)]
```

Dispatch `refine-agent`:
- inputs: session_id, phase_id, plan_path, round=N
- sources (whichever produced new comments this round):
  - review_comments_path (if review request-changes)
  - tester_report_path (if tester fail)
  - user_comments_path (optional — see "User intervention" below)

When refine returns `complete`:
- Increment round counter.
- **Re-dispatch review-agent and tester-agent** (round N+1, in parallel).

When refine returns `replan-needed` → surface, stop.

### Round caps (hardcoded)

- Review loop cap: **3 rounds**.
- Tester loop cap: **2 rounds**.

If caps exhausted with status still not clear → pause with summary:
```
[session: <id> | phase: <phase-id> | review-wall hit (round 3) | tester-wall hit (round N)]
Stage 5 did not converge. Outstanding:
  review: <K> [blocker]/[must-fix] open
  tester: <M> failures open
Surface to user. Recommended actions:
  - Inspect review-comments.md and tester-report.md.
  - /mar:iterate plan "<adjustment>" if the contract was wrong.
  - /mar:replan if scope/approach needs to change.
  - Manual edits + /mar:continue ship to re-enter at Step 3.
```

Update `session.md`: `status: stuck-review-wall` or `stuck-tester-wall`. Stop.

### User intervention (optional)

If a `phases/<id>/user-comments.md` file exists at start of a refine round, refine-agent reads it as an additional source. The user creates this file freely — no command needed. Refine treats user comments same as agent comments. After refine consumes them, archive the file: `mv user-comments.md user-comments.consumed-<ts>.md`.

## Step 4 — Integrate gate (branch by autonomy)

Once Stage 5 clears (review approve + tester pass), advance to integrate.

Update `session.md`: `current_stage: integrate`, `last_activity: now`.

### `interactive` / `normal` / `streamlined` — gate (pause)

Set `status: awaiting-approval`. Report:

```
[session: <id> | phase: <phase-id> | stage: review+tester → integrate (gate)]
Phase <phase-id> Stage 5 clear.
  verify: pass
  review: approve (round <n>, <comments_count_total> comments resolved)
  tester: pass (round <n>, <scenarios_count> scenarios)

Next:
  /mar:integrate                            → run integrate-agent (commit story + .brain/ writebacks)
  /mar:iterate plan "<note>"                → adjust plan and rebuild (regenerates issue-body too)
  /mar:replan                               → discard plan and start over
```

Stop.

### `autonomous` — skip gate, continue

Log timeline: `<ts> autonomous auto-dispatching integrate`. Inline-dispatch `/mar:integrate`'s pipeline.

In Step 1 (no GitHub), autonomous's integrate produces INTEGRATION.md and (if writebacks not skipped) writes them. **In Step 1, autonomous does NOT push or open a PR — Step 2 wires that in.** The phase artifact stays local.

Skip `.brain/` writebacks for autonomous (per v2 spec).

## Step 5 — Between-phase handling (L/XL only)

After integrate completes for a phase, if more phases remain, branch on `autonomy`:
- `interactive` / `normal`: stop and report: "Phase complete. Next phase: <id>. Run `/mar:plan` to proceed."
- `streamlined` / `autonomous`: between-phase compaction (orchestrator main thread compacts, retains meta-plan + last phase's summary), then auto-run `/mar:plan` for the next phase. No ack pause.

After the final phase integrates: stop. Report session summary.

## Always-on safeguards (every mode)

These pause regardless of autonomy:
- Manual step unmet
- Scope violation (PreToolUse hook fired)
- Test-fail after refine loop exhausted (build loop)
- Replan requested
- **execute-step-wall hit** (v7) — a single step's internal iteration cap (3) was exhausted. Surfaces step number + failed verify command output.
- **Review-wall** (Stage 5 review cap exhausted)
- **Tester-fail-cap** (Stage 5 tester cap exhausted)
- Unresolved `[QUESTION]` on plan in autonomous mode
- Secret-file write attempt
- `derive-issue-body.py` failure (if iterate-plan happens mid-ship)

## Rules

- Stop conditions in every mode: see "Always-on safeguards" above.
- `interactive` / `normal` / `streamlined`: never commit from `/mar:ship` — commit happens via `/mar:integrate` → `/mar:approve integrate`.
- `autonomous`: `/mar:ship` auto-dispatches integrate at Step 4 — but Step 1 autonomous does NOT push or open a PR (Step 2 adds that).
- Keep the main session context lean — workers carry the heavy context.
- Compact between phases for L/XL (mandatory).
- Stage 5 round counters increment only after a refine checkpoint, not on each agent dispatch.
