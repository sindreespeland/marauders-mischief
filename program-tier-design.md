# Program tier — design doc (draft, rev 2)

Status: **design-stage, not built.** Origin: `temp-ideas.md` "## Program tier" section, refined through maintainer sparring sessions 2026-05-27 and 2026-05-28. Reuses the F2/F3/F4 readability findings from `smoke-test-findings.md`. Target: a `mar` release **after v0.14** (the program tier reuses patterns v0.14 is still hardening). Rev 2 supersedes the first draft; git history holds rev 1.

---

## Read this first

The **program tier** is a 4th level above the existing `session → phase → stage` flow, for **genuinely large, production-ready greenfield apps that span many sessions**. Not MVPs — the full intended app, built coherently over time.

It is a **memory layer, not a planning layer.** The framework's superpower is fresh context per session (no rot); the price is amnesia — session N knows nothing of sessions 1..N-1, so it re-derives (waste) or contradicts (incoherence). The program tier cures the amnesia by holding a persistent **spine** of what's been *decided* (charter, contracts, decisions, NFR invariants, integration-state). Plans still live in sessions and die with them.

**What "efficient" means here.** The win is **zero re-derivation + continuous integration** — coherence across a long sequential build, and no late-assembly death. It is *not* parallel speedup. Parallelism is real but backloaded (it's earned by contract stability, which arrives late). Judge this tier on coherence and non-waste, not wall-clock.

It is **not org-simulation.** No persistent "architect agent" or "QA lead agent" — those reaccumulate the context rot the framework beats. Instead: **you are the persistent architect**, agents stay amnesiac-but-sharp, and the spine is your externalized memory that fresh agents read. "Architect" means *the decision-maker who carries the vision and accumulated judgment across sessions* — **not** someone who already knows the full design. The birth sparring generates architecture *with* you; it does not assume you arrive with it.

**Reframing is the normal case, not the exception.** You cannot design a large app up front; you learn as you build. The spine's whole purpose is to make reframing **cheap and safe** instead of rare — because every decision has one canonical home and every contract knows its dependents, a reframe's blast radius is *computable* instead of unknown. The build sequence is a **living queue**, not a fixed plan (§7).

The shape in one paragraph: a program is **born** through human-led sparring that generates a high-level living **charter** (after a market/moat kill-gate, when the program is market-facing). It's built by a sequence of **slice-sessions** — a walking skeleton first (narrow but production-grade), then thickening slices that integrate continuously toward the *full* app. The spine **propagates** changes forward/up/backward so nothing goes stale, and **reframes** are handled at four scales (§7). When the build is done the durable subset **graduates** into `.brain/`, and the program retires.

---

## 1. Problem

Sessions (S/M/L/XL) work for self-contained initiatives. They break for a single large greenfield app built over many sessions:

- **Amnesia.** A fresh-context session re-derives decisions earlier sessions already made, or contradicts them.
- **Late integration.** Subsystems built in isolation, assembled near the end — where big builds die.
- **Coherence over time.** No single context holds the architecture long enough; it drifts.
- **The density wall (F4).** You can't fix this by scaling a session up — a session big enough to hold a whole app hits the "too long to read with confidence" wall.
- **Reframing has no home.** Decisions evolve as you build; without a spine, a pivot either silently rots old code or forces a re-derivation cycle.

The fix is a layer *above* the session that remembers decisions without holding plans.

## 2. Core thesis

- **Memory, not planning.** The spine holds what's *decided*; never what's *planned*.
- **Human as architect.** The program tier turns the maintainer into the persistent tech lead. The spine is the architect's memory organ for a fleet of fresh implementers. The agent *generates* architecture from your vague input; you steer and decide (§4).
- **No org-simulation.** Persistent role-agents reintroduce rot. Externalize memory + contracts; keep agents fresh.
- **Reframing is first-class.** The spine makes change cheap and visible (§7), not rare.
- **Production-ready, full scope.** The charter owns the complete intended app. Skeleton-first is build-*order*, never scope-reduction (§11).
- **Battle-tested core, faithfully ported.** ADRs → decisions log; interface-first → contracts; walking skeleton → slice-first decomposition; the-code-is-truth → re-ground-from-code + code-derived change-impact.

```
Program      ← NEW: spans many sessions, holds the living spine (memory)
  └─ Session ← unchanged: each is a normal S–XL run, linked to the program
       └─ meta-plan → phases → stages   ← unchanged
```

## 3. The spine

Bounded **working memory** of an active build. Lives at `sessions/programs/active/<id>/` (symmetric with `sessions/active/` for sessions; archived to `sessions/programs/archive/<id>/` at graduation).

```
sessions/programs/active/<id>/
  charter.md            # PRD + subsystem map + walking-skeleton def + build sequence (living queue) + index
  nfr-invariants.md     # the production-ready bar every slice inherits (NEW — §11)
  contracts/            # one file per cross-subsystem seam; each has status + version + dependents
  decisions.md          # append-only ADR log (decision / rationale / status: active|superseded|reversed)
  open-questions.md     # unresolved, each tagged with the slice-session that owns resolving it
  pending-reframes.md   # queued reframe decisions awaiting a human call (NEW — used by yolo mode, §9)
  integration-state.md  # per-subsystem: isolated | verified | needs-reverify
```

The spine is **not `.brain/`.** `.brain/` is durable, program-agnostic repo memory read by every session including the feature sessions that come *after* the build. The spine is program-scoped and retires at graduation (§12). For a greenfield program, `.brain/` starts near-empty — the spine is the accumulator, `.brain/` is the sink. (The spine files and their `.brain/` graduation targets are deliberately the same *concepts* — graduation is a promote-in-place, not a translation; §12.)

**Hard rule:** every fact has **one canonical home**. The charter *links* to a contract, never restates it (same `plan.md`-canonical / issue-body-derived rule, lifted up). This is what prevents duplicate-copy staleness and what makes reframing's blast radius computable.

**v1 scope decision:** assume **one program per repo** (a large greenfield app *is* the repo). Multi-program-per-repo is a monorepo-of-products case, deferred to v2. This collapses a lot of structural complexity and makes the spine ≈ a richer `.brain/` that's "live during the build, curated after."

## 4. Birth — `/mar:program-start "<seed>"`

The most human-directed moment in the whole framework. Never autonomous. Produces the charter through staged **strawman-and-react** sparring. Two inviolable rules:

- **Reading is not the bottleneck.** Every agent turn emits *only* deltas — gaps, proposals, disagreements — bounded length, conclusions not reasoning. The agent never restates your idea back to you. The charter assembles from already-approved pieces, so there's never a final wall to read (the F2/F4 defense, built in).
- **The agent generates; you steer.** You bring the vision, the domain truth, the priorities, the judgment ("that won't work for my users"). The agent brings architectural vocabulary, patterns, and turns your vague input into *concrete options with tradeoffs*. The agent leads each stage with a concrete proposal (often via AskUserQuestion + previews), never an open "what do you want?" — **and never assumes you already hold the architecture.**

### The vision/skeptic dialectic at birth

Architecture sparring runs a **generative-vs-critical pair**, because the skeptic alone biases everything toward timid (it only ever contracts):

- **Vision/ambition lens** — pushes "what could this be," counters the default of proposing the smallest, most obvious architecture.
- **Skeptic** — feasibility + anti-gold-plating + anti-premature-specification.
- **You arbitrate.** Synthesis surfaces the **range** (ambitious pole + skeptical pole); it must **not average** them — an averaged middle is often worse than either. You make the call.

(This dialectic applies at birth and architecture moments only. See §10 for where the vision lens does and does not belong.)

### Stages

| Stage | What happens | Gate |
|---|---|---|
| **0 — Risk read** | Two cheap reads: tech-novelty risk + market-crowding risk. Scales everything below, including whether the moat gate fires. | — |
| **A — Idea intake** | You dump the idea (long prompt fine). Agent returns *only* gaps + proposed fills + where the architecture is thin. No restatement. | — |
| **B — Market / moat** | Cheapest, most decisive check, done **first** — **when the program is market-facing.** Does this exist? How do we angle/moat it into something genuinely greenfield? Skipped (or reduced to a formality) for internal tools / contracted builds where the build decision is already made — Stage 0's market-crowding read is the trigger. | **GO / PIVOT / KILL** (when it fires) |
| **C — Architecture sparring** | Agent *generates* a strawman subsystem map from your input; vision+skeptic pair refines it; you steer. Feasibility sparring woven in on high-novelty pieces (skipped for "merge two proven concepts"). | — |
| **D — Skeleton + sequence** | Pick the walking skeleton (2–3 candidates with tradeoffs; AskUserQuestion + previews). Lay out the build sequence as a **living queue**. Seed `draft` contracts at the seams the skeleton touches. Author `nfr-invariants.md` (the production bar). | — |
| **E — Assembly + skeptic + birth** | Assemble `charter.md`; skeptic checks coherence + pushes against gold-plating; you final-approve; create program issue + sub-issue tree. | human approve |

**The market/moat kill-gate** is the headline when it fires. No defensible angle → `program-start` ends in "don't build this," minutes spent, not a planning cycle. Nothing downstream runs until B clears.

**Why architecture is behind market but ahead of research:** no point architecting a dead idea (kill-gate first); but the agent architects *with* you, so research *pressure-tests* the architecture rather than generating it.

**Stopping discipline (default; tuned by dogfooding):** birth stops when the skeleton is buildable and exercises every seam, the NFR bar is set, and no architecture unknown is flagged blocking by you. The Stage E skeptic actively pushes against over-specification — "this is enough to *start* building; the rest is learned by building, and reframing (§7) is cheap."

**Charter stays high-level and living.** Firm: outcome, subsystem map (boxes more than arrows), the walking skeleton, the NFR bar, the **full intended scope**. Mostly `draft`: contracts (they harden during the build). You will not get it right first try — that's the operating assumption, handled by §7.

## 5. Slice-sessions

A slice = a normal session, linked to a program via `/mar:session-start --program <id>`. It reads the relevant spine slices at start (§13 read-path) and runs the unchanged 3-tier flow.

- **The walking skeleton is always first, single, sequential.** It is **narrow but production-grade** — the thinnest end-to-end thread that touches every seam, built to the *full* quality bar (error handling, telemetry, tests per `nfr-invariants.md`). It is **not an MVP and not a lesser product.** Its jobs: (a) prove the seams/contracts are right before width is built against them, and (b) **instantiate the production patterns every later slice copies.** Defaults to the `tracer-bullet` decomposition strategy.
- **"Not in the skeleton" means build-order, not scope.** Subsystems absent from the skeleton (auth, billing, dashboard) are absolutely in the final app; they arrive as full slices, to the same bar.
- **Program-linked slices are trimmed (efficiency + coherence).** The charter already holds product/domain/prior-art context and the high-level decomposition. A program-linked slice **injects charter + relevant contracts instead of re-running meta-research** on what's already decided. Meta-research fires only for genuinely new territory the charter doesn't cover. This kills re-derivation (the amnesia tax) and closes **F3** (a fresh slice re-deciding settled substrate). Program-linked slices also **default to smaller sizes** — the program did the heavy decomposition, so most slices are S/M.
- **After the skeleton, parallelism is *earned by contract stability*.** Two slices run in parallel iff their file-scopes don't overlap (existing `check-scope.py` fencing) **and** neither mutates a contract the other depends on **and** the shared-seam contracts are `ratified`. Default sequential; parallel is opt-in and mostly pays off in `streamlined`/`autonomous` mode. Parallelism *ramps up* as the architecture hardens (§14).
- **The contract is the synchronization primitive** (semantic); the scope hook is the file-level one. When parallelism lands, contract-scope needs *machinery* (a `check-scope` analog), not convention (§14).

**Continuous integration, not a late cliff:** because slices are vertical (thicken the skeleton) rather than subsystem-isolated, the whole app stays working after every slice. An **integration-verification** step runs after each merge to confirm the end-to-end skeleton still passes **and that the slice meets the NFR bar** (§11). Session archive → `integration-state.md` update is automatic (it's not a contract change).

## 6. Propagation & anti-staleness

"We'll never get it right first try" is the operating assumption. Routine changes move in three directions; each has a mechanism. Larger reframes are §7. The invariant that makes it safe: **one canonical home per fact + every contract's dependents are computable.**

1. **Forward (spine → new sessions): free.** Sessions never cache; they read the live spine at start (with worktrees: from the integration branch, never your own branch — §14). No staleness unless something caches.
2. **Upward (a session learns the charter was wrong → spine): proposal + gate.** The framework diffs a session's plan against the spine slices it read; divergence = a spine-change proposal, surfaced early at planning and confirmed at the writeback gate. The charter *evolving* as a first-class event, not silent drift.
3. **Backward (spine change → already-built code): versioned contracts + reconciliation.** Approving a contract change (a) bumps its version, (b) flips its dependents to `needs-reverify` in `integration-state.md`, (c) generates reconciliation work items (folded into the current slice or a dedicated reconciliation slice-session — §7). Old code can't silently rot — it shows un-verified with a task against it.

**Change-impact analysis — code-derived primary, declared the hint.** Computing a contract's dependent set on a version bump is the genuinely hard part. The primary mechanism is **code-derived** (grep the contract's symbols/imports — the-code-is-truth); the contract's declared dependent list is the *hint* that catches what grep misses. (Rev 1 had this backwards: a hand-maintained dependent list rots silently, and in v1 *you* maintain it by hand.) *Measure:* missed-dependent rate (stale ships) vs over-reconciliation (thrash). Prototype-first (§16).

Plus a **re-ground-from-code** pass (§17) for the fourth staleness case: the code moved but nobody declared it. Can't be caught by propagation rules — read reality and reconcile.

## 7. Reframing (the four scales)

Reframing is normal. The spine makes it cheap and safe, not rare. Reframes come at four scales, each with a proportionate mechanism:

| Scale | Example | Mechanism | Cost |
|---|---|---|---|
| **1 — Local / technical** | "use Postgres not SQLite," restructure a function | Normal in-slice `iterate`/`revise` on the plan. Never touches the spine. | trivial |
| **2 — Contract** | "approval flow needs an extra state" | §6.3 backward propagation: version bump → dependents flip to `needs-reverify` → reconciliation tasks. Human-gated. | bounded, visible |
| **3 — Subsystem** | "merge billing + approval," "add a notifications subsystem" | Charter delta: add/merge box → new `draft` contracts + queued slices; OR deprecate → migration tasks + **log *why* in `decisions.md` as `reversed`** (so a fresh slice doesn't re-add what you killed). | a sparring round + cascade |
| **4 — Charter / concept** | "voice-first doesn't work, go form-first," "the moat is actually X" | **`/mar:program-respar`** — a targeted return to birth-style sparring, scoped to the part being reframed (vision+skeptic pair, you arbitrate). Produces a charter delta + the full contract/subsystem/slice cascade. Not a rebirth. | a real sitting |

### The build sequence is a living queue

This is the operating principle behind on-demand reframing. The charter holds an **ordered intention** (the build sequence), not a fixed plan. Slice-sessions are planned in detail **just-in-time**. Reframing = **edit the spine + insert a reconciliation session + reorder the queue.** Sessions keep stable dated IDs; "session 3 vs 4" is just *position in the queue*, which is fluid.

**Worked example (Scale 4, discovered mid-build).** You've built sessions 1 and 2. While planning session 3 in detail, you realize a pivot that changes what session 2 built:

1. Pause planning 3.
2. **`program-respar` (the spine edit)** — update charter/contract to the new direction. Quick; separate from build work; gated by you. Change-impact (code-derived) flips session 2's subsystem to `needs-reverify` and generates reconciliation work items.
3. **The reconciliation becomes the new "3"** — a reconciliation session that *amends* session 2's output to match the corrected spine. You do **not** redo 1 and 2 from scratch.
4. The originally-planned "3" — now on the corrected foundation — becomes "4." Everything downstream slides.

**Reconcile-first vs deferrable.** Default is reconcile-first when the pivot touches a seam the next session depends on (the example above). But `integration-state` (`needs-reverify` + blast radius) lets you *see* when a pivot's code-impact doesn't block the next session — then you may proceed and reconcile later, knowingly. Default reconcile-first; the visibility lets you deviate safely instead of building on stale ground by accident.

**The two steps stay distinct:** (a) `program-respar` updates the *decided truth*, (b) the reconciliation session does the *build work*. Keeping them separate is what stops a pivot from silently rewriting code without a recorded decision.

## 8. (reserved)

## 9. Autonomy at the program tier (incl. yolo mode)

| Moment | interactive / normal | streamlined / autonomous |
|---|---|---|
| Birth (`program-start`) | full sparring | **never autonomous** — always human |
| Market/moat kill-gate | human | **never autonomous** — always human |
| Slice-session internals | per existing autonomy matrix | per existing autonomy matrix |
| Upward writeback (non-contract, e.g. decisions append) | gate | may auto |
| **Contract change / Scale-4 reframe** | **human-gated** | **human-gated, but queued not blocking** (yolo, below) |
| Reconciliation task *generation* | automatic | automatic |
| Integration-verification (incl. NFR bar) | automatic; failure → safeguard | automatic; failure → safeguard |
| Graduation | human-gated | human-gated |

**The load-bearing rule:** contract/charter changes stay human-owned *even in autonomous mode*. A wrong auto-"absorb" silently corrupts a ratified contract every future session trusts — blast radius = the whole app. The single highest-stakes failure mode in the framework.

### Yolo mode — total autonomy after sparring (`autonomous-program`)

The goal: you did the hard architectural thinking in birth sparring; now build the whole app without gating every phase. You can't have *both* "never bother me" *and* "safely change a ratified contract" — so the resolution is **build-around, don't block:**

- Runs every slice end-to-end with no gates, for every slice whose contracts are **stable** (green paths).
- When it hits a reframe needing a human call (Scale 2–4), it **does not halt the program.** It parks *that* slice, logs the proposed reframe to `pending-reframes.md` (red on the board), and **continues with other buildable slices.**
- **Blast-radius decides park vs halt:** a *local* reframe parks one slice; a *foundational* one (touches the skeleton/core seam everything depends on) halts dependent work so you don't pile slices on a wrong assumption. Change-impact (§6) computes which.
- You return at a milestone (or whenever) and **batch-clear the queue** in one sparring sitting (a mini `program-respar`); approved reframes insert reconciliation sessions (§7).

This is near-total autonomy (you're not gating every phase) with the irreducible safety floor intact, and it **doesn't stall** on the reframes you know are inevitable. A safeguard, **`contract-drift hit`**, fires when a slice's plan diverges from a ratified contract — in yolo mode it queues; in interactive mode it pauses.

## 10. The vision/skeptic dialectic — where it applies

Your observed pain is **two different failure modes**, and only one is fixed by a vision lens:

- **"Doesn't think big"** (timid architecture, misses the bigger opportunity) → fixed by the **vision/ambition lens** (a generative counterweight to the skeptic).
- **"Cuts corners / minimal effort at build"** → **not** fixed by a vision lens (it would just add scope). Fixed by **quality-bar enforcement**: `nfr-invariants.md` + completeness checks against charter scope + the tester.

Where the vision lens belongs:

- **Birth / architecture sparring (§4): yes, strongly.** Paired with the skeptic, arbitrated by you. Surface the range, never average.
- **Approach-selection in a slice plan: yes, but leashed.** "Did we pick the *right* approach within this slice's committed scope" — not "let's add more." Charter scope is the leash.
- **Execution (execute-step): no.** Minimal-faithful-to-plan is *correct* here; a vision lens = scope creep and chaos.

Roster impact: a `visionary-research-agent` alongside the existing `skeptic-research-agent`, plus an explicit vision+skeptic pair at architecture sparring. Synthesis presents both poles; the human (or a strong synthesis step) decides.

## 11. Production-ready & scope (no MVP nonsense)

The goal is a **complete, production-ready app**, not an MVP. Three layers keep "full functionality" and "no over-engineering" from conflicting, by operating at different altitudes:

- **The charter owns scope, and it's generous.** It holds the *full intended production app* — every subsystem, all the functionality actually needed. "Done" = the skeleton fully thickened to the complete charter, at the production bar. Graduation doesn't happen until then. Skeleton-first is build-order and de-risking, **never** scope reduction.
- **`nfr-invariants.md` owns the production bar.** The cross-cutting rules every slice inherits — auth consistency, retry/timeout on external calls, observability, error handling, authz. The walking skeleton *instantiates* these (it's the reference implementation later slices copy); integration-verification *checks* against them. This is what stops "each slice works but the app isn't production-ready" — vertical slices can each locally satisfy their contract while violating a program-wide invariant.
- **The skeptic only trims gold-plating.** It cuts speculative abstraction *within a slice* ("billing doesn't need a plugin architecture for one payment provider") and *premature specification at birth*. It **never** cuts charter scope — it will never say "drop billing," only "build billing without the speculative layer."

So: full functionality is protected by the charter; over-engineering is trimmed by the skeptic; production quality is enforced by the NFR bar. No layer conflicts; nothing needed gets skimped.

## 12. Graduation — `/mar:program-graduate`

When the build is done (skeleton fully thickened to the full charter, at the NFR bar), promote the **durable subset** into `.brain/`:
- architecture decisions → `.brain/DECISIONS.md`
- "what we're building / who for" → `.brain/CONTEXT.md`
- ratified contracts + NFR invariants → `.brain/` (new `ARCHITECTURE.md` or `.brain/contracts/`)

Because the spine files and their `.brain/` targets are the same *concepts* (§3), graduation is a **promote-in-place**, not a translation. A **mandatory re-ground-from-code pass** runs first (§17) — never graduate a fictional spine.

Archive the scaffolding (open-questions, pending-reframes, integration logs, drift history) under `sessions/programs/archive/<id>/`. From here, feature-improvement sessions read `.brain/` like normal; the retired spine is reference, not live.

Human-gated (writes `.brain/`, which is human-curated — consistent with "never write `.brain/` during autonomous integrate").

## 13. Read-path — the F4 wall, one level up (first-class risk)

Every program-linked slice injects spine slices at start. If that injection is verbose, **every slice-session start carries a reading tax** — the F4 density wall reincarnated at the program tier, and the #1 thing to get right for "efficient." This is elevated from "prototype it" to a named design risk.

- *Start (prototype):* reuse `ops/memory/` retrieval (`compile.py`/`query.py`) over the spine + always-inject the charter overview + the NFR bar + the contracts the slice declares it touches (from the subsystem map). Inject *instead of* re-running meta-research on settled territory (§5).
- *Measure:* injected-token budget vs re-derivation/contradiction rate.

## 14. Worktrees / parallelism

Defer full per-session-worktree plumbing — parallelism is a later, autonomy-gated feature. When built:
- **Worktree-per-parallel-session** (not per-phase). `git worktree add` at slice start; `remove` at merge/archive. Phases stay sequential within the session's worktree.
- Spine writes serialize via the merge queue + the human-gated drift gate.
- Per-window pointer files are gitignored, so each worktree gets its own; `check-scope.py` works unchanged.
- **Real cost:** N full checkouts = N× build artifacts/deps/dev-servers. Not free for big apps.
- **Contract-scope needs machinery, not convention.** "Two slices don't mutate a shared contract" is currently human-discipline (reading the subsystem map). The highest-blast-radius failure shouldn't be convention-protected — when parallelism lands, add a `check-scope` analog: does a slice's plan declare the contracts it touches, and is any depended-on by a concurrently-active slice?

**The one worktree invariant to build *now*, even for sequential slices:** read the spine from the **integration branch** (`git show main:sessions/programs/active/<id>/charter.md`), never from the worktree's own branch snapshot. Makes forward-propagation and future parallelism correct; retrofitting later risks silently shipping stale-architecture builds.

## 15. GitHub mapping

The work tree = **native sub-issues, 3 levels**; only the top level is new:

| Tier | GitHub object | Derived from (canonical file) |
|---|---|---|
| Program | tracking issue (top) | `charter.md` |
| Session | sub-issue | `meta-plan.md` |
| Phase | sub-issue | `plan.md` |
| (code) | one PR per phase | — |

**Hard rule: the spine stays in git files; GitHub artifacts are derived views.** Issues are mutable and lossy — never the source an agent reads as truth. `charter.md` canonical → program issue is a regenerated mirror.

**Project board deferred to v2.** The Projects-v2 roadmap board (auto-flipped status fields, generated reconciliation sub-issues, group-by-subsystem) is a real sync surface that breaks (API churn; you hand-editing an issue and desyncing from the canonical file). `/mar:program-status` reading the spine files gives the same situational awareness with zero sync burden. The sub-issue tree is fine and low-risk; the board is nice-to-have, not core.

## 16. The two prototype-before-specifying algorithms

Tune against a real program, not a spec:

- **Read-path retrieval** (§13) — which spine slices to inject so a fresh session is grounded but not drowned.
- **Change-impact analysis** (§6) — computing a contract's dependents on a version bump. *Start:* code-derived (grep symbols/imports) primary; declared dependents as the hint. *Measure:* missed-dependent rate vs over-reconciliation.

## 17. Build sequencing & dogfood

- **After v0.14.** The program tier reuses F2 (gate density), F3 (research-vs-decision boundary — the drift gate *is* F3 at program scope), and F4 ("Read this first"). v0.14 de-risks this tier.
- **v1 is honest manual bookkeeping.** The charter-steward (automated spine writer + drift gate) is deferred to v2 — you can't automate drift resolution before seeing real drift. So v1 puts spine writeback, change-impact, and dependent-tracking on *you*, by hand, every session. **The v1 dogfood question is "is the spine the right set of files / does the propagation + reframe model hold," NOT "is it low-effort."** The leverage is the v2 automation; don't kill a good structure for a v2-shaped reason.
- **Dogfood target:** a real large greenfield app — `marauders-mischief` itself isn't greenfield. The **digital-employee platform** (from the live smoke test) is the candidate: enough subsystems (intake, transcription, quote-gen, comms, approval, billing, dashboard) to genuinely span sessions, and market-facing (exercises the moat gate).
- **Build order:** spine + birth (incl. vision/skeptic pair) + sequential slices + reframe (`program-respar`) + graduation first (single-track, end-to-end usable) → then the two algorithms (§16) tuned on the dogfood run → then yolo mode + parallelism/worktrees.

## 18. Command surface

New:
- `/mar:program-start "<seed>"` — runs birth (§4). May end in KILL.
- `/mar:program-respar` — targeted re-sparring for a Scale-4 reframe (§7); produces a charter delta + cascade.
- `/mar:program-status` — program state: subsystems, integration-state, open contracts/questions, pending reframes, slice progress (reads spine).
- `/mar:program-graduate` — promote durable subset → `.brain/`, archive scaffolding (§12).
- `/mar:program-stop` — abandon/pivot a whole program mid-build (logs *why* in `decisions.md`); the mid-flight equivalent of the birth kill-gate.
- `/mar:program-reground` — manual re-ground-from-code pass (§17); also runs mandatorily before `program-graduate` and before `program-respar`.
- `/mar:program-list` — programs in the repo.

Changed:
- `/mar:session-start --program <id>` — links a slice-session: injects spine slices (instead of re-researching settled territory), defaults `tracer-bullet` for the skeleton slice and smaller sizes for thickening slices, files the session issue under the program tracking issue.

Reused as-is: the whole session/phase/stage flow, gates, scope hook, PR-native flow, retrospect.

## 19. Decisions & remaining open questions

**Decided (2026-05-27 / 2026-05-28):**
- **One program per repo in v1.** Multi-program (monorepo-of-products) deferred to v2.
- **Walking skeleton = narrow but production-grade**, sets the NFR bar; not an MVP.
- **Birth sparring generates architecture with you**, doesn't assume you arrive with it; runs a vision+skeptic dialectic, you arbitrate, never average.
- **`nfr-invariants.md`** added to the spine as the production-ready bar; checked by integration-verification.
- **Program-linked slices inject charter context instead of re-researching settled territory**, and default smaller.
- **Change-impact is code-derived primary, declared the hint.**
- **Reframing is four-scale**; Scale-4 gets `/mar:program-respar`; the build sequence is a living queue; reconcile-first is the default with blast-radius visibility to defer.
- **Yolo mode = build-around-don't-block** with a `pending-reframes.md` queue and blast-radius park-vs-halt; contract/charter changes stay human-owned.
- **Vision lens is for "think big," not "cuts corners"** — the latter is quality-bar enforcement.
- **GitHub Project board deferred to v2**; sub-issue tree only in v1.
- **Moat kill-gate is conditional** on the program being market-facing (Stage 0 triggers).
- **Integration-verification = both:** cheap automatic smoke + NFR check after every merge, PLUS a dedicated integration slice-session at milestones.
- **New birth-only research capabilities:** a `moat`/differentiation lens, a `feasibility` mode distinct from the skeptic's failure-modes, and a `visionary`/ambition lens.
- **Charter-steward agent stays deferred to v2** — build the spine's automated writer + drift gate only after the manual writeback flow shows what real conflicts look like.
- **Re-ground-from-code cadence (§17):** manual `/mar:program-reground` anytime + *mandatory* before `program-graduate` + *mandatory* before `program-respar` (never re-architect against a spine that already lies about the code). No "every N slices" — too noisy.
- **Vision/skeptic arbitration:** human arbitrates at birth (foundational, rare, cheap to attend); a synthesis step may decide at leashed in-slice approach-selection (frequent, low-blast-radius — gating each on the human reintroduces F2/F4 gate-fatigue). The synthesis step must **record both poles** in the plan and never average.
- **`pending-reframes.md` ordering:** reuse `decisions.md` discipline — each queued reframe is timestamped; batch-clear processes them in order, where a later reframe can mark an earlier one `superseded` before either is applied. No interaction-detection machinery in v1 (manual resolution at the respar sitting); automate only if the dogfood shows reframes routinely collide.

**Still open:**
- (none — pending what the dogfood surfaces.)
