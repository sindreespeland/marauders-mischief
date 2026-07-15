---
description: Birth a program — the 4th tier above session/phase/stage, for large greenfield apps spanning many sessions. Human-led sparring that produces a living charter (spine). NEVER autonomous. May end in KILL.
---

You are birthing a **program**: a persistent memory spine above sessions, for a
large, production-ready greenfield app built over many sessions. The seed is: $ARGUMENTS

This is the most human-directed moment in the whole framework. By default **it is
never autonomous** — you do not build anything here; you produce a living charter
through staged strawman-and-react sparring.

**The one exception is yolo mode** (`autonomous-program`), invoked *only* by
`/mar:program-yolo` with `--yolo <prd-file>`. That is a deliberately-authorized
autonomous birth seeded by a PRD — distinct from an *accidental* autonomous
invocation, which must still refuse. When `--yolo` is present, follow the
**Yolo birth** overrides in each stage below; everything else (stage order,
artifacts, the spine written at E) is identical. If you reach this command from an
autonomous context **without** `--yolo`, refuse and tell the user to run it
directly (see Rules).

## Two inviolable rules (apply to every stage)

1. **Reading is not the bottleneck.** Every turn you emit emits *only deltas* —
   gaps, proposals, disagreements — bounded length, conclusions not reasoning.
   **Never restate the user's idea back to them.** The charter assembles from
   pieces they already approved, so there is never a final wall to read.
2. **You generate; the user steers.** The user brings the vision, domain truth,
   priorities, and judgment. You bring architectural vocabulary and turn vague
   input into *concrete options with tradeoffs*. Lead each stage with a concrete
   proposal — never an open "what do you want?" — and never assume the user
   already holds the architecture. You architect *with* them.

## Yolo birth — per-stage overrides (only when `--yolo <prd-file>` was passed)

In yolo mode the human is not in the loop. Run **every stage in order, producing
every artifact**, but apply these overrides. The two inviolable rules still hold;
the seed is the PRD, and *you* arbitrate where the human normally would.

| Stage | Human-mode gate | Yolo override |
|---|---|---|
| 0 Risk read | (no gate) | unchanged |
| A Intake | prompt user to dump the idea | **no prompt** — the PRD file content *is* the intake. Still emit gaps/proposed-fills/thin-spots to `birth/intake.md`; resolve the gaps yourself with the most defensible assumption and record each as an `assumption` in `birth/intake.md`. |
| B Moat kill-gate | human GO/PIVOT/KILL | **auto-pass GO and PIVOT** (on PIVOT, re-run once with the chosen angle, then continue). **KILL still halts** — do not autonomously build something research says shouldn't exist; write `birth/moat.md`, report the KILL verdict, and stop. |
| C Architecture sparring | user arbitrates the vision↔skeptic range | **you arbitrate** — converge on the subsystem map yourself, favoring the production-grade middle; never average. Record the pick + why in `birth/architecture.md`. |
| D Skeleton / sequence / NFR | user picks among 2-3 skeleton candidates | **you pick** the narrowest candidate that still exercises every seam; record the rejected candidates + rationale in `birth/skeleton.md`. |
| E Birth gate | human `/mar:approve program` | **auto-approve** — run the coherence skeptic, then execute the `/mar:approve program` write-spine steps inline. |

After E, write yolo config into the spine and hand back to the driver (see the
**Yolo handoff** step). Do **not** print the human "Next: /mar:session-start"
line — the driver continues from here.

## Step 0 — Preflight

0. **Parse `--yolo <prd-file>`** out of `$ARGUMENTS` if present. The path must
   exist and be non-empty (error and stop otherwise). Read its full content as
   the **seed/intake**; the remaining `$ARGUMENTS` (if any) is ignored. Set
   `MODE=yolo`. Also parse `--drift-policy <park-halt|auto-decide>` (default
   `park-halt`) — recorded into the spine for the driver. If `--yolo` is absent,
   `MODE=human` and the seed is `$ARGUMENTS` as before.
1. Resolve a program id: `<kebab-slug>` from the seed (2-4 words). If
   `sessions/programs/active/<id>/` already exists, suffix `-2`, `-3`, …
2. Do NOT create the spine yet — it is written only at Stage E, after the user
   approves (in yolo, after auto-approve). Hold all stage outputs in
   `sessions/programs/active/<id>/birth/` (create that dir now; it is archived
   into the spine or discarded at the end).

Print breadcrumb at the top of every stage:
```
[program: <id> | birth | stage: <0|A|B|C|D|E>]
```

## Stage 0 — Risk read

Two cheap reads, each one short paragraph. They *scale* everything below.

- **Tech-novelty risk:** is this proven parts composed (low) or genuinely
  unproven (high)? High novelty → weave feasibility sparring into Stage C.
- **Market-crowding risk:** crowded space (high) or open (low)? This decides
  whether the Stage B moat gate fires hard or is a formality.

Also classify **program type** here: `market-facing` (a product that must be
defensible) vs `internal/contracted` (build decision already made). This gates
Stage B.

Output `birth/risk-read.md`. No user gate — continue.

## Stage A — Idea intake

Prompt the user (plain text) to dump the idea (a long prompt is fine):

> Tell me what you want to build — vision, who it's for, anything you already
> know about how it should work. Don't worry about structure. I'll come back
> with gaps and a proposed shape, not a summary.

Then return **only**: gaps, proposed fills, and where the architecture is thin.
No restatement. Write `birth/intake.md`. No gate — continue to B.

## Stage B — Market / moat (the kill-gate)

**Fires only when Step 0 classified the program `market-facing`.** For
`internal/contracted` programs, write a one-line `birth/moat.md` noting "skipped
— internal/contracted, build decision already made" and continue to C.

When it fires, this is the cheapest, most decisive check, done **first** — most
ideas should die here, in minutes, not after a planning cycle.

1. Dispatch research via Task for the market/moat lens. Reuse existing agents:
   - `prior-art-research-agent` (does this exist? who does it already?)
   - `product-research-agent` (the differentiation / moat angle)
   Inputs: `program_id`, `goal` = seed, `kind: greenfield`, `round: 1`,
   `additional_direction`: "Focus on prior art and a defensible angle. The
   verdict we need is GO / PIVOT / KILL." Outputs under `birth/`.
2. Synthesize a **GO / PIVOT / KILL** recommendation with a one-paragraph why.

Gate (always human — never auto, in any mode):
```
[program: <id> | birth | stage: B → moat gate]
Verdict: <GO | PIVOT | KILL>
<one paragraph: does it exist, what's the defensible angle, what to pivot to>

Your call:
  /mar:program-start continues only if you say GO or give a PIVOT direction.
  Reply: "go" | "pivot: <new angle>" | "kill"
```

- `kill` → archive `birth/` notes, remove the empty program dir, end: "Not
  building this. Spent minutes, not a planning cycle." **Stop.**
- `pivot: <angle>` → re-run Stage B once with the new angle, then re-gate.
- `go` → continue to C. Nothing downstream runs until B clears.

## Stage C — Architecture sparring (vision + skeptic dialectic)

You **generate** a strawman subsystem map from the intake — boxes (subsystems),
their responsibilities, and the seams between them. Then run the dialectic:

1. Dispatch **`visionary-research-agent`** via Task: `program_id`, `seed`,
   `stage: architecture`, `current_strawman` = your map, `other_role_outputs` =
   the Stage B outputs. → `birth/visionary.md`.
2. Dispatch **`skeptic-research-agent`** via Task (reused): `session_id` =
   program_id, `goal` = seed, `kind: greenfield`, `round: 1`,
   `other_role_outputs` = [your strawman, `birth/visionary.md`, Stage B outputs].
   → `birth/skeptic.md`. On high tech-novelty (Step 0), also ask it for a
   feasibility read distinct from failure-modes.

> **Apex model at birth.** Dispatch both agents above with the model override
> `claude-fable-5` (effort `xhigh`). Birth architecture sparring is the rarest,
> highest-blast-radius decision in a program — a wrong subsystem map poisons
> every downstream slice — so it runs on the apex model. This is a per-dispatch
> override only: the agents' frontmatter default (`claude-opus-4-8`) still
> governs their reuse elsewhere — `skeptic-research-agent` in every session's
> Stage 2a, `visionary-research-agent` leashed at slice approach-selection — so
> those keep running on Opus 4.8. (Fable requires 30-day data retention; under
> ZDR these dispatches 400 — fall back to omitting the override.)

Present the **range** to the user — the ambitious pole (visionary) and the
skeptical pole (skeptic), with the cost of each. **Do not average them.** Use
AskUserQuestion where the choice is a clean fork; otherwise spar in plain text.
The user arbitrates. Converge on a subsystem map. Write `birth/architecture.md`.

No hard gate — the user steers inline. Continue to D when the map settles.

## Stage D — Skeleton + sequence + NFR bar

1. **Walking skeleton.** Propose **2-3 candidates** via AskUserQuestion (with
   `preview`s showing the thread + which seams each exercises + the tradeoff).
   The skeleton is **narrow but production-grade** — the thinnest end-to-end
   thread touching every seam, built to the full NFR bar. It is build-ORDER,
   not scope reduction. The user picks.
2. **Build sequence.** Lay out the living queue: skeleton first, then thickening
   slices. An ordered intention, not a fixed plan.
3. **NFR bar.** Draft `nfr-invariants.md` content — the production-ready rules
   every slice inherits, which the skeleton instantiates. Keep it to what this
   app needs (the skeptic prunes speculative bars).
4. **Seed contracts.** For every seam the skeleton touches, draft a `draft`
   contract.

Write these into `birth/` (skeleton.md, sequence.md, nfr-invariants.md,
contracts/). No gate — continue to E.

## Stage E — Assembly + skeptic + birth

1. **Assemble** `charter.md` from the already-approved pieces (intake outcome,
   architecture map, skeleton, sequence, scope). Populate `## Read this first`
   LAST as a structured extraction (outcome, subsystems, skeleton, open-call
   count) — never a separate summarize pass.
2. **Coherence skeptic.** Dispatch `skeptic-research-agent` once more over the
   assembled charter (apex override: `claude-fable-5`, effort `xhigh`, same as
   Stage C): does it cohere, and **where is it over-specified?** The
   skeptic actively pushes against gold-plating — "this is enough to *start*
   building; the rest is learned by building, and reframing is cheap."
3. **Stopping discipline:** birth is done when the skeleton is buildable and
   exercises every seam, the NFR bar is set, and the user flags no blocking
   architecture unknown. Do not over-specify contracts — they harden during the
   build.

**Final gate (human approve — always):**
```
[program: <id> | birth | stage: E → birth gate]
Charter assembled: (preview "## Read this first" verbatim in chat)
  Subsystems: <N>   Skeleton: <one line>   Seam contracts (draft): <K>
  Open questions: <Q>   Skeptic: <coherent | trim these: …>

Approve to birth the program:
  /mar:approve program        → write the spine + create the program tracking issue
  /mar:iterate program "<note>"→ adjust the charter before birth
  (or /mar:program-start to restart birth, or "kill")
```

On `/mar:approve program`:
1. Materialize the spine from templates under `ops/workflow/templates/program/`
   into `sessions/programs/active/<id>/`:
   - `charter.md`, `nfr-invariants.md`, `decisions.md`, `open-questions.md`,
     `pending-reframes.md`, `integration-state.md`, and `contracts/<seam>.md`
     per seeded contract. Substitute `{{PROGRAM_ID}}`, `{{PROGRAM_NAME}}`,
     `{{SEED}}`, `{{CREATED}}` (ISO8601 now), and the drafted content.
   - Seed `decisions.md` with the load-bearing birth decisions (architecture
     pick, skeleton choice, any PIVOT from Stage B) as `active` ADRs.
3. Create the program tracking issue (top of the 3-level sub-issue tree) via
   `gh issue create` — title `program: <name>`, body derived from
   `## Read this first`. Record the issue number in `charter.md` frontmatter.
   Hard-block on non-zero `gh` exit; surface stderr.
4. Archive `birth/` notes under the spine for provenance.
5. **Yolo config (MODE=yolo only).** Add to `charter.md` frontmatter:
   `autonomy: yolo`, `drift_policy: <park-halt|auto-decide>`, and
   `prd_source: <prd-file path>`. (In human mode these keys are omitted; their
   absence means a normally-gated program.) This frontmatter is what every later
   command reads to know the program runs hands-off and how to treat drift.

## Step — Yolo handoff (MODE=yolo only)

Do not stop. Print a compact birth summary, then **return control to
`/mar:program-yolo`'s build loop** with the program id — the driver picks the
first slice off the build sequence and keeps going. (When invoked standalone in
human mode, skip this step and use Step — Report instead.)

```
[program: <id> | born (yolo) | drift-policy: <policy>]
  subsystems: <N>  skeleton: <one line>  seam contracts: <K>  build queue: <S> slices
→ driver: building slice 1/<S>
```

## Step — Report (human mode)

```
Program born: <id>
  subsystems: <N>
  walking skeleton: <one line>
  seam contracts: <K> (draft)
  tracking issue: #<n>

Next: /mar:session-start --program <id>   (builds the walking skeleton first)
```

## Rules

- **Never autonomous — except authorized yolo.** Birth and the moat gate are
  human in every mode *unless* invoked with `--yolo <prd-file>` (only
  `/mar:program-yolo` does this), the deliberately-authorized PRD-seeded path. If
  invoked from an autonomous context **without** `--yolo`, refuse and tell the
  user to run it directly. Even in yolo, a **KILL** verdict at Stage B halts —
  yolo removes the human from *gating*, not from the floor that says "don't build
  a dead idea."
- **Deltas only, never restate.** Enforce rule 1 at every stage.
- **Most ideas die at B.** A KILL is a success, not a failure.
- Do NOT write to `.brain/` — that is the graduation sink, written only at
  `/mar:program-graduate`.
- Do NOT start building. Birth ends at the spine; slices build.
