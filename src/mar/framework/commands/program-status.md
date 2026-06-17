---
description: Show one program's state — subsystems, integration-state, open contracts/questions, pending reframes, slice progress. Reads the spine files. Read-only.
---

Show the state of a program by reading its spine. Read-only. The spine **files**
are the source of truth — never an issue or board.

Optional argument: `/mar:program-status <id>`. If omitted and exactly one active
program exists, use it. If omitted and several exist, list them and ask which.

## Step 1 — Resolve

Resolve `<id>` to `sessions/programs/active/<id>/`. If it's only under
`sessions/programs/archive/`, say so (graduated — read `.brain/` for its durable
memory) and still summarize from the archived spine.

If it doesn't exist, error and suggest `/mar:program-list`.

## Step 2 — Read the spine

Read, but do not modify:
- `charter.md` — outcome, subsystem map, walking skeleton, build sequence.
- `nfr-invariants.md` — count the invariants (the production bar).
- `integration-state.md` — per-subsystem status; reconciliation tasks.
- `contracts/*.md` — count by status (`draft` / `ratified` / `deprecated`).
- `open-questions.md` — open count, blocking count.
- `pending-reframes.md` — queued reframes, and any `foundational` ones (those
  halt dependent work).
- `decisions.md` — count `active` / `superseded` / `reversed`.

Cross-reference slice progress: scan `sessions/active/*/session.md` and
`sessions/archive/*/session.md` for `program: <id>` to find this program's
slice-sessions. Map them onto the charter build queue (which are done, which is
in flight, which is next) and combine with `integration-state.md`.

## Step 3 — Report

```
Program: <id> — <outcome one-liner>
  status: active | graduated
  mode: <human-gated | yolo (drift-policy: <policy>)>   ← from charter frontmatter `autonomy`
  last activity: <date>

Architecture
  subsystems: <N>   contracts: <draft D / ratified R / deprecated X>
  NFR invariants: <I>

Integration (CI heartbeat)
  verified: <list>   isolated: <list>   needs-reverify: <list, RED if any>
  open reconciliation tasks: <count>

Build queue (living)
  next slice: <name>   |   done: <k> / <total>   |   skeleton: <built? y/n>

Attention
  blocking open questions: <count>
  pending reframes: <count>  (foundational, halts work: <count>)
```

End with the single most useful next action (e.g. "next: `/mar:session-start
--program <id>`", or "clear the queue: `/mar:program-respar`" if foundational
reframes are parked).
