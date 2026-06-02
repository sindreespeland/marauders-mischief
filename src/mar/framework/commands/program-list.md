---
description: List programs in this repo — active (building) and archived (graduated). Read-only.
---

List the programs in this repo. Read-only — touches nothing.

## Step 1 — Scan

- Active: every dir under `sessions/programs/active/*/` containing a `charter.md`.
- Archived (graduated): every dir under `sessions/programs/archive/*/`.

If neither dir exists, report: "No programs yet. Birth one with
`/mar:program-start \"<seed>\"`." and stop.

## Step 2 — Read one line each

For each active program, read `charter.md` frontmatter (`program`, `status`,
`created`, `last_activity`) and the `## Read this first` outcome line. Count
subsystems from the subsystem-map table and count `status: needs-reverify` rows
in `integration-state.md`.

## Step 3 — Report

```
Active programs:
  <id>  — <outcome one-liner>
         subsystems: <N>  | needs-reverify: <R>  | last activity: <date>

Archived (graduated):
  <id>  — graduated <date>

Detail: /mar:program-status [<id>]
```

If exactly one active program exists, hint that `/mar:program-status` with no
argument will default to it.
