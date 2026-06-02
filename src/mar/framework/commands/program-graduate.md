---
description: Graduate a finished program — promote its durable subset into .brain/, archive the spine. Human-gated (writes .brain/). Runs a mandatory reground first.
---

The program is done (the walking skeleton is fully thickened to the complete
charter, at the NFR bar). Retire it: promote the durable, program-agnostic
subset into `.brain/` (read by every future feature session), and archive the
program-scoped scaffolding. The spine retires; its memory persists.

Argument: `/mar:program-graduate <id>` (defaults to the sole active program).

## Step 1 — Preconditions

1. Resolve `<id>` to `sessions/programs/active/<id>/`. Error via
   `/mar:program-list` if absent.
2. **Build must be done.** Every subsystem in `integration-state.md` is
   `verified` (none `isolated`/`needs-reverify`); no open reconciliation tasks;
   no `queued` entries in `pending-reframes.md`. If not, refuse and list what's
   outstanding — graduating a half-built program loses the live spine before the
   work is finished.
3. No slice-session of this program is mid-flight.

## Step 2 — Mandatory reground (never graduate a fictional spine)

Run `/mar:program-reground <id>` inline. If it surfaces discrepancies, **stop**
and require them reconciled first. Only a clean (or fully-reconciled) spine
graduates. This is non-negotiable.

## Step 3 — Compose the promotion (do not write `.brain/` yet)

The spine and its `.brain/` targets are the same *concepts* (promote-in-place,
not translate). Compose the durable subset:

| Spine source | → `.brain/` target | What moves |
|---|---|---|
| `decisions.md` (`active` only) | `DECISIONS.md` | the decisions that outlive the build (drop `superseded`/`reversed` except where the *why* is still load-bearing) |
| `charter.md` outcome + subsystem map | `CONTEXT.md` | what we built / who for |
| `contracts/*.md` (`ratified`) + `nfr-invariants.md` | `ARCHITECTURE.md` (new) or `.brain/contracts/` | the durable interfaces + the production bar |
| `charter.md` stack picks | `STACK.md` | technology decisions (if not already there) |

Write the composed promotion to `sessions/programs/active/<id>/graduation.md`
as a preview — proposed `.brain/` writes, per-target, full text ready to apply.
Do **not** touch `.brain/` yet.

## Step 4 — Human gate (always; `.brain/` is human-curated)

Show `graduation.md` inline. `.brain/` is human-curated — consistent with the
"never write `.brain/` during autonomous integrate" rule, graduation is
human-gated in **every** mode.

```
Graduation preview: sessions/programs/active/<id>/graduation.md
  → .brain/DECISIONS.md: <N> decisions
  → .brain/CONTEXT.md: <update>
  → .brain/ARCHITECTURE.md: <K> ratified contracts + NFR bar
  → .brain/STACK.md: <M> picks

Approve to graduate:
  /mar:approve graduate     → apply .brain/ writes + archive the spine
  /mar:iterate graduate "<note>"  → adjust the promotion preview
```

## Step 5 — On approval: apply + archive

1. Apply the composed `.brain/` writes (promote-in-place). Refuse any write to a
   gitignored `.brain/` file (e.g. `PEOPLE.md`).
2. Move the spine: `sessions/programs/active/<id>/` →
   `sessions/programs/archive/<id>/` (via `mv`). Keep the scaffolding
   (open-questions, pending-reframes, reground reports, birth notes, integration
   logs) as archived reference — it's history, not live.
3. Update the program tracking issue: close it with a comment linking the
   archived spine and the `.brain/` promotion. (Hard-block on `gh` failure;
   surface stderr.)
4. Report:
   ```
   Program graduated: <id>
     .brain/ updated: DECISIONS (+<N>), CONTEXT, ARCHITECTURE (+<K>), STACK (+<M>)
     spine archived: sessions/programs/archive/<id>/
     tracking issue #<n> closed

   From here, feature sessions read .brain/ as normal. The retired spine is
   reference, not live.
   ```

## Rules

- **Human-gated in every mode.** Graduation writes `.brain/`; never autonomous.
- **Reground is mandatory and blocking** (Step 2). No exceptions.
- Refuse to graduate an unfinished build (Step 1.2). The spine is the live
  memory — don't retire it with work outstanding.
- Promote-in-place: the durable subset moves to its canonical `.brain/` home; do
  not leave a duplicate live in both places (that's the staleness the whole tier
  fights).
