"""Adapter for the Claude Code harness.

Claude Code reads:
- Subagents from `.claude/agents/*.md`
- Slash commands from `.claude/commands/<namespace>/*.md`
- Settings (hooks, permissions, env) from `.claude/settings.json`

This adapter validates that manifest targets land within those conventions
and provides merge strategies for `.claude/settings.json` (where mar owns
its hook entries) and `.gitignore` (where mar appends its known entries).
"""

from __future__ import annotations

from typing import Any

from mar.adapters.base import Adapter, MergeStrategy


class ClaudeSettingsMerge(MergeStrategy):
    """Merge mar's hook entries into .claude/settings.json.

    Stub for v0.1 — full implementation lands in task #6 (the
    settings.json owned-keys merge work).
    """

    def merge(
        self,
        existing: str | None,
        framework: str,
        context: dict[str, Any],
    ) -> str:
        raise NotImplementedError(
            "claude_settings merge — see task #6 (settings.json owned-keys merge)"
        )

    def extract_owned(self, content: str) -> str | None:
        raise NotImplementedError(
            "claude_settings extract_owned — see task #6"
        )


class GitignoreAppendMerge(MergeStrategy):
    """Append mar's known entries to .gitignore inside a managed block.

    The managed block is delimited by sentinel comments so mar can replace
    it cleanly on `mar update` without disturbing user-added entries.
    """

    MAR_MARKER_BEGIN = "# >>> mar managed >>>"
    MAR_MARKER_END = "# <<< mar managed <<<"

    def merge(
        self,
        existing: str | None,
        framework: str,
        context: dict[str, Any],
    ) -> str:
        existing_lines = (existing or "").splitlines()
        cleaned = self._strip_managed_block(existing_lines)

        framework_lines = framework.strip().splitlines()
        block = [self.MAR_MARKER_BEGIN, *framework_lines, self.MAR_MARKER_END]

        if cleaned and cleaned[-1] != "":
            cleaned.append("")
        result = cleaned + block

        return "\n".join(result).rstrip() + "\n"

    def extract_owned(self, content: str) -> str | None:
        lines = content.splitlines()
        try:
            start = lines.index(self.MAR_MARKER_BEGIN)
            end = lines.index(self.MAR_MARKER_END)
        except ValueError:
            return None
        return "\n".join(lines[start + 1 : end])

    def _strip_managed_block(self, lines: list[str]) -> list[str]:
        result: list[str] = []
        inside = False
        for line in lines:
            if line == self.MAR_MARKER_BEGIN:
                inside = True
                if result and result[-1] == "":
                    result.pop()
                continue
            if line == self.MAR_MARKER_END:
                inside = False
                continue
            if not inside:
                result.append(line)
        return result


class ClaudeCodeAdapter(Adapter):
    """Install layout for Claude Code."""

    name = "claude"

    #: Directory prefixes (trailing slash) where framework files may land.
    ALLOWED_DIR_PREFIXES: tuple[str, ...] = (
        ".claude/",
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
            f"target {target!r} is not within an allowed path for the Claude Code adapter; "
            f"allowed: {sorted(self.ALLOWED_FILES)} or under "
            f"{list(self.ALLOWED_DIR_PREFIXES)}"
        )

    def merge_strategies(self) -> dict[str, MergeStrategy]:
        return {
            "claude_settings": ClaudeSettingsMerge(),
            "gitignore_append": GitignoreAppendMerge(),
        }
