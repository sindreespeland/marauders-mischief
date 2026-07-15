# Cursor CLI adapter — design

> **Status:** settled design (all decisions resolved, §7). Tracking issue: #30 (v1).
> **Depends on:** #27 (one active session per working tree) — landed. That work
> retired `CLAUDE_CODE_SSE_PORT`, the biggest Claude coupling in the session layer.

---

## 0. Goal

Let `mar init` target **Cursor CLI** (`cursor-agent`) as a second harness, so a
user can run mar sessions in either Claude Code or Cursor — alternating, one
active session per working tree (#27), separate worktrees for parallelism.

**Not** a runtime model-router. This is install-time only: an adapter decides
*which harness files mar writes*, not which model runs a phase.

## 1. The lever: Cursor already reads Claude's files

Cursor CLI natively ingests `CLAUDE.md` and `.claude/agents/*.md`, and exposes a
`CLAUDE_PROJECT_DIR` hook alias. So the cheapest adapter **adds** Cursor-native
files on top of the existing `.claude/` payload rather than re-emitting everything.

## 2. Capability mapping

| Primitive | Claude Code | Cursor CLI | Port cost |
|---|---|---|---|
| Project context | `CLAUDE.md` | reads `CLAUDE.md` as-is | none |
| Subagents | `.claude/agents/*.md` (`tools`, `model`) | reads `.claude/agents/`; native `.cursor/agents/*.md` (`readonly`, `is_background`) | low — reuse `.claude/`; lose per-agent tool allowlist |
| MCP | `.mcp.json` (`mcpServers`) | `.cursor/mcp.json` (`mcpServers`) | trivial — same schema |
| Permissions | `settings.json → permissions` | `.cursor/cli.json → permissions` (`Shell` vs `Bash`) | easy |
| Commands | `.claude/commands/mar/*.md` + frontmatter → `/mar:*` | `.cursor/commands/mar-*.md`, **plain MD**, `$ARGUMENTS` → `/mar-*` | medium — strip frontmatter; flatten + `mar-` prefix (no `:`-namespace) |
| **Hooks** | `settings.json → hooks` (~8 events) | **`.cursor/hooks.json`** (~18 events, JSON stdin/stdout) | **heavy — the real work** |

**Capability losses to accept in v1:** no per-subagent tool allowlist (only
`readonly`), no per-command model/tool frontmatter, no `AskUserQuestion` (interactive
commands fall back to typed input).

## 3. The heavy lift — hooks

mar's spine runs on 4 hooks. Cursor has all the needed events but in a separate
file, with different names. **The event→event mapping below was verified live
against `cursor-agent` 2026.06** (see §9 for the probe findings — several v1
assumptions were wrong):

| mar hook | Claude event | Cursor event | Notes |
|---|---|---|---|
| memory inject | `SessionStart` | `sessionStart` | inject via top-level `{"additional_context": …}` (NOT Claude's `hookSpecificOutput` wrapper) — verified to reach the agent |
| memory flush | `Stop` | **`sessionEnd`** | `stop` does **not** fire in the CLI; `sessionEnd` does and carries `session_id`+`transcript_path`. (Both dropped on Cursor Cloud Agents.) |
| pre-compact | `PreCompact` | `preCompact` | — |
| scope enforce (`check-scope.py`) | `PreToolUse` (Edit\|Write) | `preToolUse` | **same stdin shape as Claude** (`tool_name`/`tool_input.file_path`, PascalCase `Write`/`Delete`); block via `{"permission":"deny","agent_message":…}` on exit 0 |

Hook entries are bare `{"command": …}` — Cursor's working `hooks.json` shape has
**no `type` key**. The per-harness I/O differences are isolated in a small
`ops/workflow/scripts/harness.py` adapter (write-tool set + allow/deny envelope);
the hook scripts (`check-scope.py`, memory hooks) stay shared and harness-agnostic.
The Claude path is unchanged.

## 3.5 Models — configurable per-role (frontier-only)

mar ships 30 subagents — **25 on `claude-opus-4-8`, 5 apex planning/build agents
on `claude-fable-5`** — by deliberate design ("coherence over speed; model choice
reflects cognitive work level, not cost").
Cursor is model-agnostic, so the model becomes a **config choice**:
`mar init --models <profile>` stamps the right `model:` into each subagent and
documents the orchestrator launch model. `effort` has no Cursor analog — dropped there.

**Hard rule: no budget tiers.** Every role stays at the frontier ceiling. The only
question per task is *which* top model, never whether to drop to Haiku/Sonnet/Flash
(this also rules out GPT-5.6 Terra/Luna — Sol is the only 5.6 variant in scope).
The allowed set is `{claude-fable-5, claude-opus-4-8, gpt-5.6-sol}` — three models
total. Composer 2.5 is rejected outright (not good enough, even for mechanical
runners), and Gemini's huge-read edge evaporated once Opus 4.8/Fable 5 went 1M
context themselves.

**Two profiles:**
- **`anthropic`** (default) — Opus 4.8 baseline with the Fable 5 apex tier
  (the five planning/build agents). Identical to the Claude Code lane; **portable**
  (works under Claude Code *and* Cursor) — with the caveat that the Cursor lane
  reads the same `.claude/agents/` frontmatter verbatim, so it requires
  `cursor-agent` to accept `claude-fable-5`. If it doesn't, downgrade those five
  to `claude-opus-4-8` in the consumer repo. Fable's 30-day-retention requirement
  applies regardless of harness.
- **`best-of-breed`** — **Cursor-only** (needs multi-provider). Swaps the Anthropic
  pick for an *equal-tier* frontier peer only where the task genuinely favors it:
  GPT-5.6 Sol for build + cross-vendor verification; everything else mirrors the
  Claude Code lane (Fable apex planning, Opus 4.8 baseline).

**Research basis (July 2026, directional — see caveats):**
- **Composer 2.5 — evaluated and rejected** (maintainer call, July 2026): the
  benchmark story (SWE-bench 79.8% vs Opus 80.5%, ~250 tok/s) didn't survive
  contact — the model isn't good enough in practice, even for mechanical test
  runners. Speed never outranks frontier quality under the no-budget-tiers rule.
- **Gemini — dropped**: its slot was the 1M-context big-read niche, which stopped
  being a differentiator when Opus 4.8 and Fable 5 shipped 1M context at standard
  pricing. Fewer vendors = tighter ops surface.
- **Cross-vendor verification is the strongest doctrine fit:** GPT-5.6 Sol reviewing
  Claude-authored code/plans breaks shared blind spots — mar's "verifier ≠ worker,"
  one rung up to "≠ worker's vendor." Sol (public 2026-07-09, live in Cursor) replaces
  GPT-5.5 in every cross-vendor slot: TerminalBench 2.1 88.8% (Sol Ultra 91.9%) vs
  Mythos 5 at 88%. **Mixed signal:** on Cursor's own CursorBench, Sol posted 67.2%
  vs GPT-5.5's 72.8% at its launch — if Sol underperforms in the Cursor harness in
  practice, GPT-5.5 is the fallback pick for these slots.
- **Caveats:** benchmarks ~99% vendor-reported (scaffolding swings SWE-bench 10–20pts);
  rigorous code-review evals cap *all* models <20% F1 (the "great at bugs" story is
  consensus, not measured); **Fable 5 is re-enabled** (the #23 revert is undone —
  the apex tier below is live in the shipped frontmatter) but requires 30-day data
  retention (400s under ZDR).

**Per-agent mapping** († = also serves the **program tier** at birth/spine — highest
leverage, top-pinned):

| Agent | archetype | `anthropic` | `best-of-breed` | Why |
|---|---|---|---|---|
| domain-research | research | opus-4.8 | opus-4.8 | Reads whole codebase — Opus's 1M ctx covers it |
| research | research | opus-4.8 | opus-4.8 | Heavy library/API/doc intake — 1M ctx native |
| prior-art-research † | research | opus-4.8 | opus-4.8 | OSS/paper synthesis = reasoning; birth-critical |
| product-research † | research | opus-4.8 | opus-4.8 | JTBD/user framing; shapes the charter |
| ux-research | research | opus-4.8 | opus-4.8 | Interaction-shape reasoning, small input |
| ops-research | research | opus-4.8 | opus-4.8 | Operational-footprint reasoning |
| meta-plan-strategist | planning | **fable-5** (xhigh) | fable-5 | Chooses decomposition strategy — top of the chain |
| meta-plan-author | planning | **fable-5** (xhigh) | fable-5 | Drafts the contract — consensus planner |
| phase-plan-author | planning | **fable-5** (xhigh) | fable-5 | Phase contract + build steps |
| visionary-research † | planning | opus-4.8 *(fable-5 at birth)* | opus-4.8 *(fable-5 at birth)* | Generative "think big" — birth dispatch overrides to Fable (program-start.md); frontmatter default governs Stage 2a reuse |
| execute-step | build | **fable-5** (xhigh) | gpt-5.6-sol | Greenfield code quality on the apex model; Sol's headline strength is long-running agentic coding at half Fable's cost |
| test-runner-unit | test | opus-4.8 | opus-4.8 (low) | Mechanical run-and-parse — frontier-only means frontier here too |
| test-runner-eval | test | opus-4.8 | opus-4.8 (medium) | Runs eval set, parses pass-rate |
| test-runner-agent-flow | test | opus-4.8 | opus-4.8 (medium) | Walks scripted dialogs, checks tool calls |
| test-runner-browser | test | opus-4.8 | opus-4.8 (low) | Drives playwright, reads results |
| test-runner-perf | test | opus-4.8 | opus-4.8 (low) | Parses latency vs thresholds |
| test-strategist | test | opus-4.8 | opus-4.8 | *Decides which test kinds apply* — a planning act |
| tester | test | opus-4.8 | gpt-5.6-sol | "Does the feature truly work" = verifier → cross-vendor |
| review-agent | review | opus-4.8 | gpt-5.6-sol | Stage-5 code review — headline cross-vendor pattern; Opus (not Fable) under `anthropic` = model diversity vs the Fable worker |
| meta-plan-skeptic | review | **fable-5** (max) | gpt-5.6-sol | Adversarial coverage needs the apex; under best-of-breed, different vendor = independence |
| phase-plan-skeptic | review | opus-4.8 | gpt-5.6-sol | Same, at phase level |
| phase-research-skeptic | review | opus-4.8 | gpt-5.6-sol | Cross-checks research accuracy |
| simplify-skeptic | review | opus-4.8 | gpt-5.6-sol | Verifies deletions dead + citations real |
| skeptic-research † | review | opus-4.8 *(fable-5 at birth)* | gpt-5.6-sol | Adversary at meta-research **and program birth** — birth dispatch overrides to Fable |
| verify-agent | review | opus-4.8 | opus-4.8 | *Mechanical* adherence gate — cross-vendor adds little |
| refine-agent | refine | opus-4.8 | gpt-5.6-sol (terminal) / opus-4.8 (logic) | Test/CI failure patching = terminal-loop, GPT's strength |
| simplify-author | simplify | opus-4.8 | opus-4.8 | Cautious minimal-diff cleanup — constraint retention |
| integrate-agent † | integration | opus-4.8 | opus-4.8 | Commit story + **spine writeback** — program-tier-critical |
| meta-research-orchestrator | integration | opus-4.8 | opus-4.8 | Fuses many research outputs — synthesis |
| retrospect-agent | integration | opus-4.8 | opus-4.8 | Audits the *entire* session tree — 1M ctx native |

**Orchestrators** (commands, not subagents — launch model, documented since Cursor
can't pin model per-command): session (`/mar:ship`, `/mar:plan`) →
`cursor-agent --model claude-opus-4-8` (or `gpt-5.6-sol`) — they're dispatchers,
the cognition lives in the subagents. Program birth (`/mar:program-start`) →
`cursor-agent --model claude-fable-5` — the single highest-leverage moment in the
system runs on the apex model. Orchestration + birth-sparring is long-horizon
reasoning → frontier, always.

*Implementation (SHIPPED, v0.21): the profile is a **per-agent** map —
`framework/models/best-of-breed.yaml`, keyed by agent `name:` — because `tester` and
the skeptics share the `review`/`test` archetype yet differ from the mechanical
`verify`/runners, so an archetype-level map can't encode the picks above.
`mar init --models best-of-breed` (Cursor targets only) adds a manifest layer
(`manifest.cursor.agents.yaml`) whose `cursor_agent` renderer emits native
`.cursor/agents/*.md`: frontmatter rewritten to Cursor's schema
(`name`/`description`/`model`), the model stamped from the map, `effort` folded into
claude-* bracket notation (`claude-fable-5[effort=xhigh]`) and dropped for other
vendors, the Claude-only `tools:` allowlist dropped. Cursor prefers `.cursor/agents/`
over `.claude/agents/` on name conflict, so the emitted files override the shared
spine without touching it; re-running init with `--models anthropic` prunes them
(orphan pruning). Tests enforce agents-dir ↔ profile-map ↔ manifest sync.*

## 4. Install model — dual-install (DECIDED)

`mar init --target both` writes **both** `.claude/` and `.cursor/` payloads and they
are **committed** to the repo (harness = shared dev infrastructure; only runtime
ephemera is gitignored). The CLI is chosen at **launch** (`claude` vs `cursor-agent`),
not at install.

**Why dual-install and not `--target` per worktree:** git worktrees inherit every
*committed* file from their branch. Since the harness is committed, a worktree off
`main` already has whatever harness files `main` carries — you cannot make "this tree
Claude, that tree Cursor" without divergent branches. So both harnesses live on `main`,
every worktree gets both, and you pick the CLI when you open the lane. This also means
**`mar init` runs once**, not per worktree — a new worktree needs no re-init; the only
per-tree bits are gitignored runtime (memory `.venv`, `knowledge/`, the
`.claude/.current-session` pointer from #27), which self-regenerate on first session.

`--target claude` / `--target cursor` remain available for single-harness installs.

## 5. Adapter + manifest

- **`CursorAdapter(name="cursor")`** — `ALLOWED_DIR_PREFIXES` = `.cursor/`, plus the
  harness-neutral `.brain/`, `.mm/`, `ops/`, `sessions/`. Merge strategies:
  `CursorHooksMerge`, `CursorPermissionsMerge`, gitignore (reuse).
- **Manifest targeting (DECIDED: overlay)** — keep the base `manifest.yaml` and add a
  small **Cursor overlay** for the files that differ (`.cursor/hooks.json`,
  `.cursor/cli.json`, `.cursor/mcp.json`, `.cursor/commands/*`, and — for
  `best-of-breed` — `.cursor/agents/*`). Revisit a logical-target rewrite only if a
  third harness (codex) ever lands.
- **Hook I/O shim (DECIDED):** branch *inside* each hook script on a harness env var
  (one script, two stdin shapes) rather than duplicate per-harness wrappers. Scripts
  stay shared; only the I/O envelope differs.

## 6. Phasing

- **v1 (thin overlay, `--models anthropic`):** reuse `CLAUDE.md` + `.claude/agents/`
  verbatim (frontmatter models flow through unmodified — Opus 4.8 baseline + the
  Fable 5 apex tier; requires `cursor-agent` to accept `claude-fable-5`); emit
  `.cursor/mcp.json`, `.cursor/cli.json`,
  `.cursor/commands/*` (frontmatter stripped), `.cursor/hooks.json`. Ship the 4 hooks +
  I/O shim. Target the **local `cursor-agent` CLI only** (not Cloud Agents). Get one mar
  session running end-to-end under Cursor.
- **v2 (`--models best-of-breed`) — SHIPPED (v0.21) for the agents emission:** native
  `.cursor/agents/` with per-agent `model:` stamped from
  `framework/models/best-of-breed.yaml` via the `cursor_agent` renderer (§3.5
  implementation note). Archetype tags dropped in favor of the per-agent map (an
  archetype-level map can't encode the tester/skeptic vs verify/runner split).
  Still open from the v2 bucket: plain-text `AskUserQuestion` fallback for
  interactive commands.

## 7. Decisions (all resolved)

1. **Install model** → dual-install (`--target both`), committed once on `main`; CLI
   chosen at launch. `mar init` is not re-run per worktree (§4).
2. **Manifest** → base + Cursor overlay (§5).
3. **Hook I/O shim** → env-var branch inside each script (§5).
4. **`AskUserQuestion` fallback** → plain prompted text under Cursor (v2).
5. **Cloud Agents** → local `cursor-agent` CLI only for v1; Cloud Agents (which drop
   `stop`/`sessionStart`) out of scope — mar's memory pipeline would degrade there.
6. ~~**Composer reproducibility** → accept the silent auto-fallback.~~ **Superseded
   (v0.21):** Composer was cut from the profile entirely (model quality), so the
   auto-fallback question is moot.
7. **Models** → configurable `--models {anthropic, best-of-breed}`, frontier-only,
   per-agent map in §3.5; orchestrator → documented frontier launch model.

## 8. Out of scope

Codex adapter; runtime model routing; cross-model review (that's #25); worktree
automation; Cursor Cloud Agents; Skills (immature on Cursor).

## 9. v1 implementation status (issue #30)

**Shipped & tested:**
- `CursorAdapter` (`src/mar/adapters/cursor.py`) + registration; `supported_adapters()`
  → `(claude, cursor)`.
- Install modes (`src/mar/install.py` `INSTALL_MODES`): `claude` | `cursor` | `both`,
  layered install (base manifest + Cursor overlay). `mar init --target both`.
- Cursor overlay (`framework/manifest.cursor.yaml`): `.cursor/hooks.json` (framework),
  `.cursor/cli.json` (scaffolded starter permissions), 26 `.cursor/commands/mar-*.md`
  (rendered via `cursor_command`: frontmatter stripped + `/mar:` cross-refs rewritten
  to `/mar-`). Flattened with a `mar-` prefix — Cursor names a command by its filename
  and has no subdirectory namespace, so a `mar/` subdir is invisible to `cursor-agent`.
- `check-scope.py` harness shim (`MAR_HARNESS=cursor`): block on out-of-scope writes.
  Claude path byte-for-byte unchanged. Tests in `test_check_scope.py`,
  `test_install.py`, `test_adapters.py`.

**Live-Cursor verification (cursor-agent 2026.06) — RESOLVED, three v1 bugs fixed:**
A hook-probe harness (register every candidate event → log its stdin; run a benign
`cursor-agent -p` that writes/reads/edits/deletes files) established ground truth and
fixed what the docs-only v1 got wrong:
- **Scope enforcement never matched.** `preToolUse` *does* fire and *can* block, but it
  uses the **same** payload as Claude (`tool_name`/`tool_input.file_path`, PascalCase
  `Write`/`Delete`/`Edit`) — not the lowercase `edit_file`/`apply_patch` + `tool`/
  `arguments`/`path` the v1 shim guessed. So every write fell open → **zero
  enforcement**. Now parses the real shape and blocks via `{"permission":"deny",
  "agent_message":…}` (exit 0); proven live to actually prevent the write.
- **Memory injection no-op'd.** `sessionStart` fires and its top-level
  `{"additional_context": …}` *does* reach the agent (proven), but `session-start.py`
  emitted Claude's `hookSpecificOutput` wrapper. Now branches on `MAR_HARNESS`.
- **Memory flush hung off a dead event.** `stop` does **not** fire in the CLI; the
  flush is now on `sessionEnd` (which fires and carries `transcript_path`). Hook
  entries also dropped the unverified `type` key to match Cursor's working shape.
- **Modularity:** the only real per-harness differences (write-tool set, allow/deny
  envelope) now live in `ops/workflow/scripts/harness.py`; `check-scope.py` is
  harness-agnostic and the Claude path is unchanged (tests prove it).

**Deferred to a follow-up (noted, not silently dropped):**
- **`preCompact` fire not observed.** Wired and plausibly correct, but a short probe
  session never compacts, so it's unverified-live. Fails open if it never fires.
- **MCP parity.** Neither harness ships an MCP config today, so there's nothing to
  mirror; `.cursor/mcp.json` is a no-op gap, not a regression.
- ~~**`$ARGUMENTS` / command-namespace fidelity.**~~ **RESOLVED (v0.18.x).** Two
  corrections to the v1 assumptions: (1) Cursor 1.6+ supports `$ARGUMENTS` natively —
  no `$1`/`$2` rewrite needed. (2) Cursor names a command by **filename** and has **no
  subdirectory namespace**, so the original `.cursor/commands/mar/*.md` layout was
  invisible to `cursor-agent` (the actual bug behind "Cursor can't see the mar
  commands"). Fixed: commands install **flat** as `.cursor/commands/mar-<name>.md`
  (invoked `/mar-<name>`), and the `cursor_command` renderer rewrites in-body
  `/mar:<name>` cross-references to `/mar-<name>`.
- ~~`best-of-breed` model profile (`.cursor/agents/` emission) — v2.~~ **SHIPPED
  (v0.21):** `mar init --models best-of-breed` (Cursor targets only) emits all 30
  agents natively with the §3.5 map (Fable 5 apex planning, GPT-5.6 Sol
  build + verification, Opus 4.8 for everything else — three models total).
  Unverified-live: the Cursor model slugs (`claude-fable-5`, `gpt-5.6-sol`,
  bracket `[effort=…]` params) against a real `cursor-agent` run — verify on
  the next Cursor dogfood session.
