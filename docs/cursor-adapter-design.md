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
| Commands | `.claude/commands/mar/*.md` + frontmatter | `.cursor/commands/*.md`, **plain MD**, `$1/$2` | medium — strip frontmatter, no namespace |
| **Hooks** | `settings.json → hooks` (~8 events) | **`.cursor/hooks.json`** (~18 events, JSON stdin/stdout) | **heavy — the real work** |

**Capability losses to accept in v1:** no per-subagent tool allowlist (only
`readonly`), no per-command model/tool frontmatter, no `AskUserQuestion` (interactive
commands fall back to typed input).

## 3. The heavy lift — hooks

mar's spine runs on 4 hooks. Cursor has all the needed events but in a separate
file, with different names and a JSON-stdin/stdout protocol (exit-code-2-blocks is
shared).

| mar hook | Claude event | Cursor event | Notes |
|---|---|---|---|
| memory inject | `SessionStart` | `sessionStart` | can inject `additional_context` |
| memory flush | `Stop` | `stop` | **dropped on Cursor Cloud Agents** |
| pre-compact | `PreCompact` | `preCompact` | — |
| scope enforce (`check-scope.py`) | `PreToolUse` (Edit\|Write) | `preToolUse` / `beforeReadFile` | return `{"permission":"deny"}`; same exit-2 convention |

Work: a `CursorHooksMerge` strategy owning `.cursor/hooks.json` (separate file —
the existing `ClaudeSettingsMerge` doesn't transfer), plus a per-harness I/O shim
in the hook scripts (Cursor's stdin JSON shape ≠ Claude's). The scripts themselves
(`check-scope.py`, memory hooks) stay shared.

## 3.5 Models — configurable per-role (frontier-only)

mar ships 30 subagents, **all `claude-opus-4-8` today** by deliberate design
("coherence over speed; model choice reflects cognitive work level, not cost").
Cursor is model-agnostic, so the model becomes a **config choice**:
`mar init --models <profile>` stamps the right `model:` into each subagent and
documents the orchestrator launch model. `effort` has no Cursor analog — dropped there.

**Hard rule: no budget tiers.** Every role stays at the frontier ceiling. The only
question per task is *which* top model, never whether to drop to Haiku/Sonnet/Flash.
The allowed set is `{claude-opus-4-8, gpt-5.5, gemini-3.1-pro-preview, composer-2.5}`.

**Two profiles:**
- **`anthropic`** (default) — every agent `claude-opus-4-8`. Identical to today's
  behavior; fully **portable** (works under Claude Code *and* Cursor).
- **`best-of-breed`** — **Cursor-only** (needs multi-provider). Swaps Opus for an
  *equal-tier* frontier peer only where the task genuinely favors it: Gemini for huge
  reads, GPT-5.5 for cross-vendor verification, Composer for fast build.

**Research basis (mid-2026, directional — see caveats):**
- **Composer 2.5** (Cursor-exclusive, ~250 tok/s, 1M ctx): near-frontier on *build/edit*
  (SWE-bench 79.8% vs Opus 80.5%), **weak on deep planning & truth-critical review**.
  A build/tool-loop model — never a planner or verifier. Cursor-only (can't back a
  Claude-Code install); auto-falls-back under plan limits (reproducibility caveat).
- **Cross-vendor verification is the strongest doctrine fit:** GPT-5.5 reviewing
  Claude-authored code/plans breaks shared blind spots — mar's "verifier ≠ worker,"
  one rung up to "≠ worker's vendor."
- **Caveats:** benchmarks ~99% vendor-reported (scaffolding swings SWE-bench 10–20pts);
  rigorous code-review evals cap *all* models <20% F1 (the "great at bugs" story is
  consensus, not measured); **Fable 5 may be export-suspended — not used / not a
  dependency** (mar already reverted Fable→Opus).

**Per-agent mapping** († = also serves the **program tier** at birth/spine — highest
leverage, top-pinned):

| Agent | archetype | `anthropic` | `best-of-breed` | Why |
|---|---|---|---|---|
| domain-research | research | opus-4.8 | gemini-3.1-pro | Reads whole codebase — Gemini 1M for big reads |
| research | research | opus-4.8 | gemini-3.1-pro | Heavy library/API/doc intake, context-bound |
| prior-art-research † | research | opus-4.8 | opus-4.8 | OSS/paper synthesis = reasoning; birth-critical |
| product-research † | research | opus-4.8 | opus-4.8 | JTBD/user framing; shapes the charter |
| ux-research | research | opus-4.8 | opus-4.8 | Interaction-shape reasoning, small input |
| ops-research | research | opus-4.8 | opus-4.8 | Operational-footprint reasoning |
| meta-plan-strategist | planning | opus-4.8 | opus-4.8 | Chooses decomposition strategy — top of the chain |
| meta-plan-author | planning | opus-4.8 | opus-4.8 | Drafts the contract — consensus planner |
| phase-plan-author | planning | opus-4.8 | opus-4.8 | Phase contract + build steps |
| visionary-research † | planning | opus-4.8 | opus-4.8 | Generative "think big" at program birth — ceiling model |
| execute-step | build | opus-4.8 | composer-2.5 *(gpt-5.5 mature repos)* | Composer's purpose: fast frontier-class build |
| test-runner-unit | test | opus-4.8 | composer-2.5 | Mechanical run-and-parse — fast tool-loop fit |
| test-runner-eval | test | opus-4.8 | composer-2.5 | Runs eval set, parses pass-rate |
| test-runner-agent-flow | test | opus-4.8 | composer-2.5 | Walks scripted dialogs, checks tool calls |
| test-runner-browser | test | opus-4.8 | composer-2.5 | Drives playwright, reads results |
| test-runner-perf | test | opus-4.8 | composer-2.5 | Parses latency vs thresholds |
| test-strategist | test | opus-4.8 | opus-4.8 | *Decides which test kinds apply* — a planning act |
| tester | test | opus-4.8 | gpt-5.5 | "Does the feature truly work" = verifier → cross-vendor |
| review-agent | review | opus-4.8 | gpt-5.5 | Stage-5 code review — headline cross-vendor pattern |
| meta-plan-skeptic | review | opus-4.8 | gpt-5.5 | Adversary of an Opus plan → different vendor = independence |
| phase-plan-skeptic | review | opus-4.8 | gpt-5.5 | Same, at phase level |
| phase-research-skeptic | review | opus-4.8 | gpt-5.5 | Cross-checks research accuracy |
| simplify-skeptic | review | opus-4.8 | gpt-5.5 | Verifies deletions dead + citations real |
| skeptic-research † | review | opus-4.8 | gpt-5.5 | Adversary at meta-research **and program birth** |
| verify-agent | review | opus-4.8 | opus-4.8 | *Mechanical* adherence gate — cross-vendor adds little |
| refine-agent | refine | opus-4.8 | gpt-5.5 (terminal) / opus-4.8 (logic) | Test/CI failure patching = terminal-loop, GPT's strength |
| simplify-author | simplify | opus-4.8 | opus-4.8 | Cautious minimal-diff cleanup — constraint retention |
| integrate-agent † | integration | opus-4.8 | opus-4.8 | Commit story + **spine writeback** — program-tier-critical |
| meta-research-orchestrator | integration | opus-4.8 | opus-4.8 | Fuses many research outputs — synthesis |
| retrospect-agent | integration | opus-4.8 | gemini-3.1-pro | Audits the *entire* session tree — big-context read |

**Orchestrators** (commands, not subagents — launch model, documented since Cursor
can't pin model per-command): session (`/mar:ship`, `/mar:plan`) and program
(`/mar:program-start`) → `cursor-agent --model claude-opus-4-8` (or `gpt-5.5`).
**Never Composer** — orchestration + birth-sparring is long-horizon reasoning;
program birth is the single highest-leverage moment in the system → frontier, always.

*Implementation: add an `archetype:` tag to each agent's frontmatter; a profile is then
an `archetype→model-id` map (`models.<profile>.yaml`) the adapter stamps mechanically.
Note `tester` and the skeptics share the `review`/`test` archetype but differ from the
mechanical `verify`/runners — encode the per-agent picks above, not just archetype.*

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
  verbatim (all-Opus → no model rewrite); emit `.cursor/mcp.json`, `.cursor/cli.json`,
  `.cursor/commands/*` (frontmatter stripped), `.cursor/hooks.json`. Ship the 4 hooks +
  I/O shim. Target the **local `cursor-agent` CLI only** (not Cloud Agents). Get one mar
  session running end-to-end under Cursor.
- **v2 (`--models best-of-breed`):** emit native `.cursor/agents/` with per-agent
  `model:` stamped from the profile map (§3.5). Add `archetype:` tags. Plain-text
  `AskUserQuestion` fallback for interactive commands.

## 7. Decisions (all resolved)

1. **Install model** → dual-install (`--target both`), committed once on `main`; CLI
   chosen at launch. `mar init` is not re-run per worktree (§4).
2. **Manifest** → base + Cursor overlay (§5).
3. **Hook I/O shim** → env-var branch inside each script (§5).
4. **`AskUserQuestion` fallback** → plain prompted text under Cursor (v2).
5. **Cloud Agents** → local `cursor-agent` CLI only for v1; Cloud Agents (which drop
   `stop`/`sessionStart`) out of scope — mar's memory pipeline would degrade there.
6. **Composer reproducibility** → accept the silent auto-fallback. Composer is pinned
   only on build-lane agents; a fallback to a frontier model is an upgrade, not a
   regression. No detection machinery.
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
  `.cursor/cli.json` (scaffolded starter permissions), 26 `.cursor/commands/mar/*.md`
  (frontmatter-stripped via the new `strip_frontmatter` renderer).
- `check-scope.py` harness shim (`MAR_HARNESS=cursor`): Cursor input parsing +
  exit-code-2 block. Claude path byte-for-byte unchanged. Tests in
  `test_check_scope.py`, `test_install.py`, `test_adapters.py`.

**Deferred to a follow-up (noted, not silently dropped):**
- **Memory-hook output format under Cursor.** `sessionStart`/`stop`/`preCompact` are
  wired in `.cursor/hooks.json` and run the shared `ops/memory` scripts with
  `MAR_HARNESS=cursor`, but those scripts still emit Claude's stdout/JSON shape — so
  memory *injection* won't take effect under Cursor until they emit Cursor's
  `{"additional_context": …}` envelope. Non-fatal (hooks no-op, don't crash).
- **Live-Cursor verification of hook I/O field names.** The `check-scope.py` Cursor
  input keys (`tool`/`arguments`/`path`) and `CURSOR_WRITE_TOOLS` are best-effort from
  docs; verify against a live `cursor-agent` and adjust. Fails *open* if wrong (never a
  wrong block).
- **`$ARGUMENTS` / command-namespace fidelity.** Stripped commands keep Claude's
  `$ARGUMENTS`; Cursor uses `$1`/`$2`. Commands land at `.cursor/commands/mar/*` —
  Cursor's exact invocation name for sub-dir commands is unverified.
- `best-of-breed` model profile (`.cursor/agents/` emission) — v2.
