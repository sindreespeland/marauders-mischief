"""Behavioral tests for the check-scope.py PreToolUse hook.

Focus: the program-spine protection (the highest-blast-radius surface). The
spine is read-only except during the integrate writeback, which sets the
`.spine-writeback-active` flag. Everything else falls back to the existing
ALWAYS_ALLOW / plan-scope behavior.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from mar.install import init_repo

HOOK_REL = "ops/workflow/scripts/check-scope.py"


def _setup_repo(tmp_path: Path) -> Path:
    init_repo(tmp_path, adapter_name="claude", project_name="testproj")
    now = datetime.now(UTC).astimezone().isoformat()
    sdir = tmp_path / "sessions/active/s1"
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "session.md").write_text(
        "---\n"
        "id: s1\n"
        "status: in-progress\n"
        f"last_activity: {now}\n"
        "current_phase: null\n"
        "program: maraudr\n"
        "---\n"
    )
    (tmp_path / "sessions/programs/active/maraudr").mkdir(parents=True, exist_ok=True)
    return tmp_path


def _run(repo: Path, file_path: str) -> dict | None:
    """Invoke the hook for a Write to file_path. Returns the deny payload, or
    None when the hook allows (empty stdout)."""
    payload = {"tool_name": "Write", "tool_input": {"file_path": str(repo / file_path)}}
    proc = subprocess.run(
        [sys.executable, str(repo / HOOK_REL)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"MAR_SESSION_ID": "s1", "PATH": ""},
    )
    out = proc.stdout.strip()
    return json.loads(out) if out else None


def _is_deny(result: dict | None) -> bool:
    return bool(result) and result["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_spine_write_denied_without_flag(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    result = _run(repo, "sessions/programs/active/maraudr/charter.md")
    assert _is_deny(result)
    assert "read-only" in result["hookSpecificOutput"]["permissionDecisionReason"]


def test_spine_write_allowed_with_writeback_flag(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    (repo / "sessions/active/s1/.spine-writeback-active").touch()
    result = _run(repo, "sessions/programs/active/maraudr/contracts/auth.md")
    assert result is None  # allowed


def test_archived_spine_not_protected(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    (repo / "sessions/programs/archive/maraudr").mkdir(parents=True, exist_ok=True)
    result = _run(repo, "sessions/programs/archive/maraudr/charter.md")
    assert result is None  # graduated spine is writable (ALWAYS_ALLOW)


def test_ordinary_session_write_allowed(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    result = _run(repo, "sessions/active/s1/session.md")
    assert result is None  # ALWAYS_ALLOW


def test_resolves_via_current_session_pointer(tmp_path: Path) -> None:
    """With no MAR_SESSION_ID, the hook resolves the active session from the
    per-tree `.claude/.current-session` pointer — no CLAUDE_CODE_SSE_PORT, no
    per-window pointer dir. A spine write then denies, proving resolution worked."""
    repo = _setup_repo(tmp_path)
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude/.current-session").write_text("s1")
    payload = {
        "tool_name": "Write",
        "tool_input": {
            "file_path": str(repo / "sessions/programs/active/maraudr/charter.md")
        },
    }
    proc = subprocess.run(
        [sys.executable, str(repo / HOOK_REL)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"PATH": ""},  # no MAR_SESSION_ID — must resolve via the pointer file
    )
    out = proc.stdout.strip()
    result = json.loads(out) if out else None
    assert _is_deny(result)
    assert "read-only" in result["hookSpecificOutput"]["permissionDecisionReason"]


def _run_cursor(repo: Path, tool: str, path: str) -> subprocess.CompletedProcess[str]:
    """Invoke the hook with a Cursor-shaped payload + MAR_HARNESS=cursor.

    Cursor's `preToolUse` uses the SAME stdin shape as Claude (`tool_name` /
    `tool_input.file_path`) with PascalCase tool names — verified live against
    cursor-agent 2026.06 (file writes are `Write`, deletes `Delete`).
    """
    payload = {"tool_name": tool, "tool_input": {"file_path": str(repo / path)}}
    return subprocess.run(
        [sys.executable, str(repo / HOOK_REL)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"MAR_SESSION_ID": "s1", "MAR_HARNESS": "cursor", "PATH": ""},
    )


def test_cursor_harness_blocks_spine_via_permission_deny(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    proc = _run_cursor(repo, "Write", "sessions/programs/active/maraudr/charter.md")
    # Cursor blocks via a `{"permission": "deny"}` JSON payload on exit 0 (proven
    # live to actually prevent the write); the reason rides in `agent_message`.
    assert proc.returncode == 0
    out = json.loads(proc.stdout)
    assert out["permission"] == "deny"
    assert "read-only" in out["agent_message"]


def test_cursor_harness_blocks_delete_of_spine(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    # `Delete` is a Cursor write/mutation tool — out-of-scope deletes are blocked.
    proc = _run_cursor(repo, "Delete", "sessions/programs/active/maraudr/charter.md")
    assert json.loads(proc.stdout)["permission"] == "deny"


def test_cursor_harness_falls_open_for_non_write_tool(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    # A read-style tool isn't a write tool → no enforcement. Cursor's "allow /
    # abstain" is an empty `{}` (defers to Cursor's own permission flow), exit 0.
    proc = _run_cursor(repo, "Read", "sessions/programs/active/maraudr/charter.md")
    assert proc.returncode == 0
    assert proc.stdout.strip() == "{}"


def test_spine_write_fails_open_when_no_session(tmp_path: Path) -> None:
    repo = _setup_repo(tmp_path)
    payload = {
        "tool_name": "Write",
        "tool_input": {
            "file_path": str(repo / "sessions/programs/active/maraudr/charter.md")
        },
    }
    # No MAR_SESSION_ID and no pointer file => no active session => fail open.
    proc = subprocess.run(
        [sys.executable, str(repo / HOOK_REL)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={"PATH": ""},
    )
    assert proc.stdout.strip() == ""  # allowed (birth/graduate path)
