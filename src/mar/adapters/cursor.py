"""Adapter for the Cursor CLI harness (`cursor-agent`).

Cursor CLI natively reads several Claude-namespaced files, which is what lets a
dual install share most of its payload:

- Project context from `CLAUDE.md` (read verbatim — no Cursor-specific copy).
- Subagents from `.claude/agents/*.md` (the `anthropic` model profile reuses these
  as-is; `--models best-of-breed` additionally emits native `.cursor/agents/*.md`
  with per-agent frontier models stamped from `framework/models/best-of-breed.yaml` —
  Cursor prefers `.cursor/agents/` on name conflict, so they override cleanly).

The Cursor-specific surface this adapter governs is small and lives under `.cursor/`:

- Hooks in `.cursor/hooks.json` (a *dedicated* file — unlike Claude's shared
  `settings.json` — so mar owns it as a `framework` file rather than merging).
- CLI permissions in `.cursor/cli.json` (scaffolded once, then the user's).
- Slash commands in `.cursor/commands/*.md` (frontmatter-stripped from the shared
  command sources — Cursor commands are plain markdown).

See docs/cursor-adapter-design.md for the full rationale and the per-agent model map.
"""

from __future__ import annotations

from mar.adapters.base import Adapter, MergeStrategy
from mar.adapters.claude_code import GitignoreAppendMerge


class CursorAdapter(Adapter):
    """Install layout for the Cursor CLI harness."""

    name = "cursor"

    #: Directory prefixes (trailing slash) where framework files may land.
    #: `.cursor/` is Cursor-specific; the rest is the harness-neutral spine shared
    #: with the Claude install (`.claude/agents/` and `CLAUDE.md`, which Cursor reads,
    #: are written by the base manifest in a dual install — not by this overlay).
    ALLOWED_DIR_PREFIXES: tuple[str, ...] = (
        ".cursor/",
        ".brain/",
        ".mm/",
        "ops/",
        "research/",
        "sessions/",
    )

    #: Specific top-level files framework targets are allowed to write.
    ALLOWED_FILES: frozenset[str] = frozenset({"CLAUDE.md", ".gitignore"})

    def validate_target(self, target: str) -> None:
        if target in self.ALLOWED_FILES:
            return
        if any(target.startswith(prefix) for prefix in self.ALLOWED_DIR_PREFIXES):
            return
        raise ValueError(
            f"target {target!r} is not within an allowed path for the Cursor adapter; "
            f"allowed: {sorted(self.ALLOWED_FILES)} or under "
            f"{list(self.ALLOWED_DIR_PREFIXES)}"
        )

    def merge_strategies(self) -> dict[str, MergeStrategy]:
        # The Cursor overlay owns dedicated files (`.cursor/hooks.json` is framework,
        # `.cursor/cli.json` is scaffolded), so it needs no bespoke merge strategy.
        # `gitignore_append` is exposed for parity in case the overlay grows a
        # `.gitignore` entry; reused from the Claude adapter (identical semantics).
        return {
            "gitignore_append": GitignoreAppendMerge(),
        }
