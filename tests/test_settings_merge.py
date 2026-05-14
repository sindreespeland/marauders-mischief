"""Tests for the ClaudeSettingsMerge strategy."""

from __future__ import annotations

import json

import pytest

from mar.adapters.claude_code import ClaudeSettingsMerge


@pytest.fixture
def framework_settings() -> str:
    """Sample framework settings using Claude Code's actual hook shape.

    Each hook entry wraps a `matcher` + an inner `hooks: [{type, command}]`
    array. The `_mar` tag lives on the outer wrapper so the merge strategy
    can identify mar-owned entries to strip on update.
    """
    return json.dumps(
        {
            "$schema": "https://example.com/schema.json",
            "hooks": {
                "SessionStart": [
                    {
                        "_mar": "0.13.3",
                        "matcher": "",
                        "hooks": [{"type": "command", "command": "echo start"}],
                    }
                ],
                "PreToolUse": [
                    {
                        "_mar": "0.13.3",
                        "matcher": "Edit",
                        "hooks": [{"type": "command", "command": "echo scope"}],
                    }
                ],
            },
        }
    )


def _entry_commands(entry: dict) -> list[str]:
    """Extract all command strings from a hook entry, regardless of shape.

    Handles both:
    - new Claude Code shape: `{matcher, hooks: [{type, command}]}` (commands nested)
    - legacy flat shape: `{type, command}` (command at top level)

    Lets transition tests assert against entries regardless of which shape
    the upstream produced.
    """
    cmds: list[str] = []
    if "command" in entry:
        cmds.append(entry["command"])
    for inner in entry.get("hooks", []):
        if "command" in inner:
            cmds.append(inner["command"])
    return cmds


def test_merge_into_empty_settings_yields_framework_only(framework_settings: str) -> None:
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(None, framework_settings, context={}))
    assert "_mar" in result["hooks"]["SessionStart"][0]
    assert result["$schema"] == "https://example.com/schema.json"
    # Framework entry preserves the wrapped Claude-Code shape.
    entry = result["hooks"]["SessionStart"][0]
    assert "matcher" in entry
    assert isinstance(entry["hooks"], list)


def test_merge_preserves_user_hooks(framework_settings: str) -> None:
    existing = json.dumps(
        {
            "hooks": {
                "SessionStart": [
                    {
                        "matcher": "",
                        "hooks": [{"type": "command", "command": "echo user-hook"}],
                    }
                ]
            }
        }
    )
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(existing, framework_settings, context={}))

    session_start = result["hooks"]["SessionStart"]
    assert len(session_start) == 2
    assert any("echo user-hook" in _entry_commands(h) for h in session_start)
    assert any("_mar" in h for h in session_start)


def test_merge_preserves_unowned_top_level_keys(framework_settings: str) -> None:
    existing = json.dumps(
        {
            "permissions": {"allowedTools": ["Read", "Write"]},
            "env": {"FOO": "bar"},
        }
    )
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(existing, framework_settings, context={}))

    assert result["permissions"] == {"allowedTools": ["Read", "Write"]}
    assert result["env"] == {"FOO": "bar"}


def test_merge_strips_stale_mar_entries_on_update(framework_settings: str) -> None:
    """Old mar-tagged entries should be replaced by current framework entries.

    The stale entry uses the legacy flat shape (mar entries shipped this way
    pre-v0.13.3 — the exact case `mar init` needs to recover from after a
    user upgrades). The user-added entry uses the correct wrapped shape.
    """
    existing_with_stale = json.dumps(
        {
            "hooks": {
                "SessionStart": [
                    {"_mar": "v0.0.5", "type": "command", "command": "echo OLD"},
                    {
                        "matcher": "",
                        "hooks": [{"type": "command", "command": "echo user"}],
                    },
                ]
            }
        }
    )
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(existing_with_stale, framework_settings, context={}))

    all_commands = [
        cmd for entry in result["hooks"]["SessionStart"] for cmd in _entry_commands(entry)
    ]
    assert "echo OLD" not in all_commands
    assert "echo user" in all_commands
    assert "echo start" in all_commands  # fresh mar hook


def test_merge_recovers_from_legacy_broken_mar_shape(framework_settings: str) -> None:
    """The exact transition case: user ran `mar init` pre-v0.13.3 (flat hook
    shape, wrong $schema), then upgrades to v0.13.3 and re-runs `mar init`.

    Merge must strip the stale mar entries (regardless of their shape) and
    land fresh framework entries with the correct Claude Code shape.
    """
    broken_existing = json.dumps(
        {
            "$schema": "https://raw.githubusercontent.com/anthropics/claude-code/main/schemas/settings.json",
            "hooks": {
                "SessionStart": [
                    {"_mar": "v0.1.0", "type": "command", "command": "echo old-start"}
                ],
                "PreToolUse": [
                    {
                        "_mar": "v0.1.0",
                        "matcher": "Edit|Write",
                        "type": "command",
                        "command": "echo old-scope",
                    }
                ],
            },
        }
    )
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(broken_existing, framework_settings, context={}))

    # Schema is overwritten by framework value.
    assert result["$schema"] == "https://example.com/schema.json"

    # Stale mar entries gone.
    all_commands = [
        cmd
        for entries in result["hooks"].values()
        for entry in entries
        for cmd in _entry_commands(entry)
    ]
    assert "echo old-start" not in all_commands
    assert "echo old-scope" not in all_commands

    # Fresh mar entries have the wrapped shape.
    for hook_name, entries in result["hooks"].items():
        assert all("hooks" in e and isinstance(e["hooks"], list) for e in entries), (
            f"all entries under {hook_name} must use Claude Code's wrapped shape"
        )


def test_merge_is_idempotent(framework_settings: str) -> None:
    strategy = ClaudeSettingsMerge()
    user_settings = json.dumps(
        {
            "hooks": {
                "SessionStart": [
                    {
                        "matcher": "",
                        "hooks": [{"type": "command", "command": "echo user"}],
                    }
                ]
            }
        }
    )

    first = strategy.merge(user_settings, framework_settings, context={})
    second = strategy.merge(first, framework_settings, context={})

    assert first == second


def test_extract_owned_returns_mar_entries_only(framework_settings: str) -> None:
    strategy = ClaudeSettingsMerge()
    merged = strategy.merge(
        json.dumps(
            {
                "hooks": {
                    "SessionStart": [
                        {
                            "matcher": "",
                            "hooks": [{"type": "command", "command": "user"}],
                        }
                    ]
                }
            }
        ),
        framework_settings,
        context={},
    )

    owned = strategy.extract_owned(merged)
    assert owned is not None
    owned_data = json.loads(owned)
    # Only mar-tagged entries appear
    for entries in owned_data["hooks"].values():
        assert all("_mar" in e for e in entries)


def test_extract_owned_returns_none_when_no_mar_entries() -> None:
    strategy = ClaudeSettingsMerge()
    user_only = json.dumps(
        {
            "hooks": {
                "SessionStart": [
                    {
                        "matcher": "",
                        "hooks": [{"type": "command", "command": "user"}],
                    }
                ]
            }
        }
    )
    assert strategy.extract_owned(user_only) is None


def test_extract_owned_handles_malformed_json() -> None:
    strategy = ClaudeSettingsMerge()
    assert strategy.extract_owned("not json {") is None
