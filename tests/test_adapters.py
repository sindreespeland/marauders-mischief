"""Tests for the adapter layer."""

from __future__ import annotations

import pytest

from mar.adapters import (
    ClaudeCodeAdapter,
    CursorAdapter,
    get_adapter,
    supported_adapters,
    validate_manifest,
)
from mar.adapters.claude_code import GitignoreAppendMerge
from mar.manifest import MANIFEST_VERSION, FileClass, FileEntry, Manifest


def test_supported_adapters() -> None:
    assert supported_adapters() == ("claude", "cursor")


def test_get_adapter_returns_claude_instance() -> None:
    adapter = get_adapter("claude")
    assert isinstance(adapter, ClaudeCodeAdapter)
    assert adapter.name == "claude"


def test_get_adapter_returns_cursor_instance() -> None:
    adapter = get_adapter("cursor")
    assert isinstance(adapter, CursorAdapter)
    assert adapter.name == "cursor"


def test_get_adapter_unknown_raises() -> None:
    with pytest.raises(ValueError, match="unknown adapter"):
        get_adapter("nonsense")


def test_claude_validate_target_accepts_known_prefixes() -> None:
    adapter = ClaudeCodeAdapter()
    adapter.validate_target(".claude/agents/research-agent.md")
    adapter.validate_target(".claude/commands/mar/plan.md")
    adapter.validate_target(".brain/CONTEXT.md")
    adapter.validate_target(".mm/version")
    adapter.validate_target("ops/memory/scripts/flush.py")
    adapter.validate_target("research/ideas/README.md")
    adapter.validate_target("sessions/active/.gitkeep")


def test_claude_validate_target_accepts_known_top_level_files() -> None:
    adapter = ClaudeCodeAdapter()
    adapter.validate_target("CLAUDE.md")
    adapter.validate_target(".gitignore")


def test_claude_validate_target_rejects_foreign_harness_paths() -> None:
    adapter = ClaudeCodeAdapter()
    with pytest.raises(ValueError, match="not within an allowed path"):
        adapter.validate_target(".cursor/rules/foo.md")
    with pytest.raises(ValueError, match="not within an allowed path"):
        adapter.validate_target("/etc/passwd")
    with pytest.raises(ValueError, match="not within an allowed path"):
        adapter.validate_target("random.txt")


def test_claude_adapter_exposes_merge_strategies() -> None:
    adapter = ClaudeCodeAdapter()
    strategies = adapter.merge_strategies()
    assert "claude_settings" in strategies
    assert "gitignore_append" in strategies


def test_cursor_validate_target_accepts_cursor_and_neutral_prefixes() -> None:
    adapter = CursorAdapter()
    adapter.validate_target(".cursor/hooks.json")
    adapter.validate_target(".cursor/commands/mar/plan.md")
    adapter.validate_target(".cursor/cli.json")
    adapter.validate_target("ops/workflow/scripts/check-scope.py")
    adapter.validate_target("sessions/active/.gitkeep")
    adapter.validate_target("CLAUDE.md")
    adapter.validate_target(".gitignore")


def test_cursor_validate_target_rejects_foreign_harness_paths() -> None:
    adapter = CursorAdapter()
    with pytest.raises(ValueError, match="not within an allowed path"):
        adapter.validate_target(".claude/settings.json")
    with pytest.raises(ValueError, match="not within an allowed path"):
        adapter.validate_target("random.txt")


def test_cursor_adapter_exposes_gitignore_strategy() -> None:
    assert "gitignore_append" in CursorAdapter().merge_strategies()


def test_shipped_cursor_overlay_validates_against_cursor_adapter() -> None:
    """The Cursor overlay manifest is valid for the Cursor adapter."""
    from mar import framework_root

    overlay_path = framework_root() / "manifest.cursor.yaml"
    if not overlay_path.exists():
        pytest.skip("framework/manifest.cursor.yaml not present")

    manifest = Manifest.load(overlay_path)
    validate_manifest(manifest, get_adapter("cursor"))  # must not raise


def test_gitignore_merge_appends_managed_block() -> None:
    strategy = GitignoreAppendMerge()
    existing = "node_modules/\n*.log\n"
    framework = ".mm/\nops/memory/daily/\n"

    result = strategy.merge(existing, framework, context={})

    assert "node_modules/" in result
    assert "*.log" in result
    assert GitignoreAppendMerge.MAR_MARKER_BEGIN in result
    assert ".mm/" in result
    assert "ops/memory/daily/" in result
    assert GitignoreAppendMerge.MAR_MARKER_END in result


def test_gitignore_merge_is_idempotent() -> None:
    strategy = GitignoreAppendMerge()
    framework = ".mm/\nops/memory/daily/\n"

    first = strategy.merge("node_modules/\n", framework, context={})
    second = strategy.merge(first, framework, context={})

    assert first == second


def test_gitignore_merge_replaces_old_managed_block_on_update() -> None:
    strategy = GitignoreAppendMerge()
    framework_v1 = "old-entry/\n"
    framework_v2 = "new-entry/\n"

    v1 = strategy.merge("user-content/\n", framework_v1, context={})
    v2 = strategy.merge(v1, framework_v2, context={})

    assert "user-content/" in v2
    assert "old-entry/" not in v2
    assert "new-entry/" in v2


def test_gitignore_merge_from_empty_file() -> None:
    strategy = GitignoreAppendMerge()
    result = strategy.merge(None, ".mm/\n", context={})
    assert ".mm/" in result
    assert GitignoreAppendMerge.MAR_MARKER_BEGIN in result


def test_gitignore_extract_owned_returns_managed_block() -> None:
    strategy = GitignoreAppendMerge()
    content = strategy.merge("user/\n", ".mm/\nops/memory/daily/\n", context={})

    owned = strategy.extract_owned(content)

    assert owned is not None
    assert ".mm/" in owned
    assert "ops/memory/daily/" in owned
    assert "user/" not in owned


def test_gitignore_extract_owned_returns_none_when_no_block() -> None:
    strategy = GitignoreAppendMerge()
    assert strategy.extract_owned("just-user-content/\n") is None


def test_claude_settings_merge_is_implemented() -> None:
    """Sanity: the strategy is no longer a stub. Full tests live in test_settings_merge.py."""
    strategy = ClaudeCodeAdapter().merge_strategies()["claude_settings"]
    result = strategy.merge(None, '{"hooks": {}}', context={})
    assert result is not None


def test_validate_manifest_rejects_unknown_merge_strategy() -> None:
    manifest = Manifest(
        manifest_version=MANIFEST_VERSION,
        files=(
            FileEntry(
                source="a.json",
                target=".claude/settings.json",
                klass=FileClass.MERGED,
                merge="nonexistent_strategy",
            ),
        ),
    )
    adapter = ClaudeCodeAdapter()
    with pytest.raises(ValueError, match="unknown merge strategy"):
        validate_manifest(manifest, adapter)


def test_validate_manifest_rejects_foreign_target() -> None:
    manifest = Manifest(
        manifest_version=MANIFEST_VERSION,
        files=(
            FileEntry(
                source="a.md",
                target=".cursor/rules/foo.md",
                klass=FileClass.FRAMEWORK,
            ),
        ),
    )
    adapter = ClaudeCodeAdapter()
    with pytest.raises(ValueError, match="not within an allowed path"):
        validate_manifest(manifest, adapter)


def test_shipped_manifest_validates_against_claude_adapter() -> None:
    """End-to-end check: the shipped manifest is valid for Claude Code."""
    from mar import framework_root

    manifest_path = framework_root() / "manifest.yaml"
    if not manifest_path.exists():
        pytest.skip("framework/manifest.yaml not present")

    manifest = Manifest.load(manifest_path)
    adapter = get_adapter("claude")
    validate_manifest(manifest, adapter)  # must not raise
