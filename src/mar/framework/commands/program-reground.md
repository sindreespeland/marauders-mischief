---
description: Re-ground a program's spine against the actual code. Produces a spine-vs-code discrepancy report the human reconciles. Run anytime; mandatory before /mar:program-graduate and /mar:program-respar.
---

Reconcile a program's spine with reality. The 4th staleness case (§6 of the
design): the code moved but nobody declared it — invisible to propagation rules,
because nothing was proposed. The only fix is to read reality and compare.

Argument: `/mar:program-reground <id>` (defaults to the sole active program).

## When this runs

- **Manually, anytime** the maintainer suspects drift.
- **Mandatorily before `/mar:program-graduate`** — never graduate a fictional
  spine into `.brain/`.
- **Mandatorily before `/mar:program-respar`** — never re-architect against a
  spine that already lies about the code.

(No "every N slices" automatic cadence — too noisy. Decided 2026-05-28.)

## Step 1 — Resolve

Resolve `<id>` to `sessions/programs/active/<id>/`. Error via `/mar:program-list`
if absent. Refuse if a slice-session of this program is mid-flight (status not
`integrated`/`archived`) — reground reads a settled tree, not a half-built one.

## Step 2 — Read the spine, then read reality

For each spine claim, check it against code (the-code-is-truth):

- **Contracts** (`contracts/*.md`, especially `ratified`): grep the interface's
  symbols/imports across the codebase. Does the code still implement the
  declared interface? Did the real signature/shape drift? Are the declared
  dependents the actual dependents (code-derived primary)?
- **Subsystem map** (`charter.md`): does each box still exist as code? Any
  subsystem the code grew that the map doesn't name? Any mapped box with no code?
- **Integration-state** (`integration-state.md`): is each `verified` subsystem
  actually wired into the end-to-end thread? Any `isolated` that's really wired?
- **NFR invariants** (`nfr-invariants.md`): spot-check that the bar still holds
  (the skeleton's pattern still followed) — flag invariants the code violates.
- **Decisions** (`decisions.md`): any `active` decision the code has quietly
  contradicted (an undeclared reversal)?

This is a large read; keep it conclusions-only in chat (deltas, not a tour).

## Step 3 — Discrepancy report

Write `sessions/programs/active/<id>/reground-report.md`:

```markdown
# Reground report — <id> (<date>)

## Discrepancies
| # | Spine claim | Code reality | Kind | Proposed reconciliation |
|---|---|---|---|---|
| 1 | <contract X v2 says …> | <code does …> | drift | update spine / file task |

## Clean
<spine claims confirmed accurate — one line, so the human knows what was checked>
```

For each discrepancy, the kind is `drift` (code moved), `phantom` (spine claims
something code never built), or `undeclared` (code built something the spine
doesn't know). Proposed reconciliation is either **update the spine** (the code
is right) or **file a reconciliation task** (the spine is right, code must catch
up).

## Step 4 — Human reconciles (gate)

Show the report inline (the discrepancy table verbatim). The human decides each:

```
Reground complete: <D> discrepancies, <C> spine claims confirmed.
Report: sessions/programs/active/<id>/reground-report.md

Per discrepancy, tell me: "spine" (update the spine to match code) or
"code" (file a reconciliation task; code must catch up). Or "all spine"/"all code".
```

Apply decisions (spine updates go through the `.spine-writeback-active` flag, as
at integrate; reconciliation tasks append to `integration-state.md` and flip the
subsystem to `needs-reverify`). This step is **always human** — reground exists
precisely because automation can't see undeclared drift.

## Rules

- Read-only on code; the only writes are the report + human-approved spine
  reconciliations + reconciliation tasks.
- Never auto-resolve a discrepancy. The human is the arbiter.
- When invoked as the mandatory pre-step of graduate/respar, a clean report
  (zero discrepancies) passes straight through; any discrepancy must be
  reconciled before the caller proceeds.
