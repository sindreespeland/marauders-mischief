# CLAUDE.md

Guidance for working on **this repository** — the `marauders-mischief` package itself.

> If you're looking for what the *harness* does (the `/mar:*` workflow), read `README.md`.
> This file is about developing the tool that ships that harness.

## What this repo is

`marauders-mischief` is a Python CLI (`mar`) that scaffolds an AI-native dev
harness — a set of Claude Code subagents, slash commands, hooks, and templates —
into a consumer repo via `mar init`. The package is the **installer and packaging
layer**; the harness itself is shipped as data.

That split is the single most important thing to understand before editing:

| Path | What it is | Treat it as |
|---|---|---|
| `src/mar/*.py`, `tests/` | The `mar` CLI — install logic, manifest schema, adapters, merge strategies | **Real Python.** Lint it, test it, refactor it. |
| `src/mar/framework/**` | The harness, shipped verbatim into consumer repos by `mar init` | **Vendored payload.** Edit the *content*, but it is not part of this package's code surface. |

`src/mar/framework/` is **excluded from ruff** (`pyproject.toml` → `extend-exclude`)
and is largely **not** covered by this repo's test suite. The `.py`/`.sh` files under
`framework/scripts/` run in the *consumer's* environment, not here. Do not
"fix lint" or refactor framework files to match this package's Python conventions —
they have their own (the memory pipeline under `framework/scripts/memory/` is even
its own uv project with its own `pyproject.toml`/`uv.lock`).

One deliberate exception: **high-blast-radius hook scripts get behavioral tests
here.** `tests/test_check_scope.py` exercises `framework/scripts/workflow/check-scope.py`
against a constructed repo — a scope/spine-enforcement hook that silently fails open
is too dangerous to leave entirely to the consumer's environment.

## Architecture (the package)

The install is **manifest-driven**. `framework/manifest.yaml` declares every file
`mar init` writes, and the install loop in `src/mar/install.py` walks it.

- **`manifest.py`** — schema for `manifest.yaml`. Each `FileEntry` has a `source`
  (path within `framework/`), a `target` (path in the consumer repo), a **file
  class**, and a renderer (`copy` | `jinja`).
- **`install.py`** — `init_repo()` walks the manifest and dispatches per class,
  then writes `.mm/lockfile.json` (SHA256 of every framework file, for future
  `mar update` drift detection) and `.mm/version`.
- **`adapters/`** — harness-specific layout + merge logic. `ClaudeCodeAdapter`
  validates targets land in `.claude/` conventions and provides merge strategies.
  Only the `claude` adapter exists today; `codex`/`cursor` are roadmapped.
- **`cli.py`** — Typer app. `mar init` is implemented; `update`/`status`/`doctor`
  are stubs that exit non-zero.

### File classes (governs install + future update)

Every shipped file is one of three classes. Full detail in `docs/file-classes.md`.

- **`framework`** — owned by mar, overwritten on update. Hash-tracked in the lockfile.
- **`scaffolded`** — written once at init, then the user's forever (e.g. project
  `CLAUDE.md`, `.brain/*`). Never touched on update.
- **`merged`** — mar owns specific keys; user owns the rest of the same file
  (`.claude/settings.json`, `.gitignore`). Reconciled via a `MergeStrategy`.
  These strategies must be **idempotent** and **reversible** (mar's portion is
  re-extractable for drift detection) — preserve those invariants when editing.

## Working on it

```bash
uv sync --dev

uv run pytest                      # full suite
uv run ruff check src tests        # lint (framework/ auto-excluded)

# Smoke-test a real install against a throwaway dir:
mkdir /tmp/mar-test && cd /tmp/mar-test && git init
uv run --project ~/repos/marauders-mischief mar init
```

### Conventions

- Python **3.12+**. `from __future__ import annotations` at the top of every module.
- Frozen `@dataclass`es and `StrEnum` for schema types; raise `ValueError` with a
  specific message for invalid input (see `manifest.py` for the house style).
- Line length **100**. Ruff lint set: `E,F,W,I,UP,B,SIM`.
- Match the surrounding module's docstring density — these files are documented
  thoroughly on purpose; keep new code at the same altitude.

### When you change the manifest or framework files

- Adding/removing a file under `framework/` means a corresponding `manifest.yaml`
  entry. The two must stay in sync — an orphaned manifest entry (no source file)
  or an unlisted framework file are both bugs.
- `manifest.py`/`install.py` validate the manifest (duplicate targets, class/merge
  consistency, adapter target paths). Run `uv run pytest` after manifest edits —
  `test_manifest.py` and `test_install.py` cover most of these invariants.
- The consumer-facing project template lives at `framework/CLAUDE.md.j2` (Jinja,
  scaffolded class). It is a *different file from this one* — don't conflate them.

## Git workflow

Use the `gh` CLI for all GitHub operations (issues, PRs).

For any new feature, fix, or other unit of work:

1. **Settle the plan first.** Agree on what we're doing before touching git.
2. **Open a tracking issue** — `gh issue create` — after the plan is settled but
   *before* starting the work.
3. **Branch off `main`** for the work. Ask the human whether this should be a plain
   branch or a **git worktree** (we use worktrees when running work in parallel) —
   don't assume; the human decides per task.
4. **Do the work** on that branch/worktree.
5. **Open a PR** — `gh pr create` — when the work is done. The human reviews and
   merges it; do not self-merge.
6. **Return to `main` and pull** — `git checkout main && git pull` — once the PR is
   merged, before starting the next thing.

Never push to `main` directly or merge your own PR. The human is always in the loop
at review.

## Releasing

PyPI auto-publishes on tag push via `.github/workflows/release.yml` (OIDC trusted
publishing). The flow, per the maintainer's standing preference:

**branch → PR → wait for human review → squash-merge → tag → PyPI auto-publishes.**

Do not push to `main` or cut tags without the human in the loop.

When bumping the version, change it in **two places** — `pyproject.toml` and
`src/mar/__init__.py` (`__version__`). `release.yml` verifies the tag matches
`pyproject.toml` and will fail the release if they drift. Tags with a `-`
(e.g. `v0.2.0-rc1`) publish as pre-releases. Full procedure in `docs/release.md`.

## Status

Pre-release (Alpha). The harness build loop is hardened through v0.13.3; the
package side is stable for `init` but `update`/`status`/`doctor` are unimplemented
stubs. See the roadmap in `README.md`.

The **program tier** — a 4th level above `session → phase → stage`, a persistent
memory "spine" for large multi-session greenfield builds — has landed as
single-track v1: birth (`/mar:program-start`) → spine-linked slice-sessions
(`/mar:session-start --program <id>`) → spine writeback at integrate → graduation
(`/mar:program-graduate`). It ships new `program-*` commands, a
`visionary-research-agent`, spine templates under `framework/templates/program/`,
and the first hook test (`tests/test_check_scope.py`). Design rationale lives in
`program-tier-design.md` (rev 2).

**YOLO mode** (`/mar:program-yolo`, v1) layers fully-autonomous, PRD-seeded program
runs on top of that structure without changing it: a north-star spec is the single
seed → autonomous birth (`program-start --yolo`, gates auto-pass; a moat KILL still
halts) → a built-in driver chains autonomous slices off the build sequence → stops
at the graduation gate (graduation stays human). Contract/charter changes are never
auto-decided even here — they **park** to `pending-reframes.md` and the build flows
around them (`local`), or halt dependents (`foundational`); `--drift-policy
auto-decide` batch-clears the queue for throwaway test programs only. The drift-park
hooks live in `plan.md`/`approve.md`, gated on `charter.md` frontmatter `autonomy: yolo`.

Still deferred until a real dogfood run: `program-respar`, worktree parallelism, and
the two prototype algorithms (read-path retrieval, change-impact analysis — yolo's
blast-radius classification is a hand-rolled heuristic until the latter lands).
