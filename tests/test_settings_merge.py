"""Tests for the ClaudeSettingsMerge strategy."""

from __future__ import annotations

import json

import pytest

from mar.adapters.claude_code import ClaudeSettingsMerge


@pytest.fixture
def framework_settings() -> str:
    return json.dumps(
        {
            "$schema": "https://example.com/schema.json",
            "hooks": {
                "SessionStart": [
                    {"_mar": "v0.1.0", "type": "command", "command": "echo start"}
                ],
                "PreToolUse": [
                    {
                        "_mar": "v0.1.0",
                        "matcher": "Edit",
                        "type": "command",
                        "command": "echo scope",
                    }
                ],
            },
        }
    )


def test_merge_into_empty_settings_yields_framework_only(framework_settings: str) -> None:
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(None, framework_settings, context={}))
    assert "_mar" in result["hooks"]["SessionStart"][0]
    assert result["$schema"] == "https://example.com/schema.json"


def test_merge_preserves_user_hooks(framework_settings: str) -> None:
    existing = json.dumps(
        {
            "hooks": {
                "SessionStart": [
                    {"type": "command", "command": "echo user-hook"}
                ]
            }
        }
    )
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(existing, framework_settings, context={}))

    session_start = result["hooks"]["SessionStart"]
    assert len(session_start) == 2
    assert any(h.get("command") == "echo user-hook" for h in session_start)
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
    """Old mar-tagged entries should be replaced by current framework entries."""
    existing_with_stale = json.dumps(
        {
            "hooks": {
                "SessionStart": [
                    {"_mar": "v0.0.5", "type": "command", "command": "echo OLD"},
                    {"type": "command", "command": "echo user"},
                ]
            }
        }
    )
    strategy = ClaudeSettingsMerge()
    result = json.loads(strategy.merge(existing_with_stale, framework_settings, context={}))

    commands = [h.get("command") for h in result["hooks"]["SessionStart"]]
    assert "echo OLD" not in commands
    assert "echo user" in commands
    assert "echo start" in commands  # fresh mar hook


def test_merge_is_idempotent(framework_settings: str) -> None:
    strategy = ClaudeSettingsMerge()
    user_settings = json.dumps(
        {"hooks": {"SessionStart": [{"type": "command", "command": "echo user"}]}}
    )

    first = strategy.merge(user_settings, framework_settings, context={})
    second = strategy.merge(first, framework_settings, context={})

    assert first == second


def test_extract_owned_returns_mar_entries_only(framework_settings: str) -> None:
    strategy = ClaudeSettingsMerge()
    merged = strategy.merge(
        json.dumps({"hooks": {"SessionStart": [{"type": "command", "command": "user"}]}}),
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
        {"hooks": {"SessionStart": [{"type": "command", "command": "user"}]}}
    )
    assert strategy.extract_owned(user_only) is None


def test_extract_owned_handles_malformed_json() -> None:
    strategy = ClaudeSettingsMerge()
    assert strategy.extract_owned("not json {") is None
