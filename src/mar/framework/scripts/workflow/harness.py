"""Harness I/O adapter for the workflow PreToolUse scope hook.

`check-scope.py` is harness-agnostic; this module isolates the only two things
that actually differ between Claude Code and Cursor CLI:

  1. **Which tool names count as a write/edit/delete** (the set the hook enforces
     on — everything else falls open).
  2. **The allow / deny output envelope** the harness understands.

Everything else is shared: both harnesses fire the pre-tool hook with the same
stdin shape — ``{"tool_name": "...", "tool_input": {"file_path": "..."}}`` — using
a common PascalCase tool namespace (``Read`` / ``Write`` / ``Edit`` / ``Delete`` …).

The harness is selected by ``MAR_HARNESS`` (``cursor`` set by ``.cursor/hooks.json``;
unset ⇒ ``claude``, the default and unchanged path). Adding a third harness is one
more branch here and nothing in the hook logic.

Cursor behaviour is empirically verified against ``cursor-agent`` 2026.06 (see
``docs/cursor-adapter-design.md`` §9): ``preToolUse`` fires with
``tool_name``/``tool_input.file_path``; returning ``{"permission": "deny", …}``
blocks the call; an empty ``{}`` defers to Cursor's own permission flow (so the
hook only ever *blocks* out-of-scope writes — it never auto-approves anything).

Stdlib only — invoked per tool call, so it must stay fast.
"""

import json
import os
import sys

#: Which harness invoked the hook. Cursor's `.cursor/hooks.json` exports
#: ``MAR_HARNESS=cursor``; Claude Code leaves it unset (the default).
HARNESS = os.environ.get("MAR_HARNESS", "claude").strip().lower()

# File-mutating tool names, per harness. Both share a PascalCase namespace, but
# the available tools differ:
#   - Claude: Edit / Write / MultiEdit (NotebookEdit deliberately falls open, as
#     it always has — preserved to keep the Claude path byte-for-byte).
#   - Cursor: Write (create + full-content rewrite) and Delete are what
#     cursor-agent emits live; Edit / MultiEdit / Search_replace are included
#     defensively for other models / future releases that may use them.
_CLAUDE_WRITE_TOOLS = frozenset({"Edit", "Write", "MultiEdit"})
_CURSOR_WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "Delete", "Search_replace"})

#: The set this install enforces on.
WRITE_TOOLS = _CURSOR_WRITE_TOOLS if HARNESS == "cursor" else _CLAUDE_WRITE_TOOLS


def read_event() -> tuple[str, dict]:
    """Parse the pre-tool hook payload from stdin → ``(tool_name, tool_input)``.

    Identical stdin shape on both harnesses. Returns ``("", {})`` on malformed or
    empty input, so the caller falls open.
    """
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return "", {}
    if not isinstance(data, dict):
        return "", {}
    tool = data.get("tool_name") or ""
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    return tool, tool_input


def is_write_tool(tool_name: str) -> bool:
    """True when ``tool_name`` mutates files and so should be scope-checked."""
    return tool_name in WRITE_TOOLS


def emit_allow() -> None:
    """Allow the tool call and exit.

    Claude: empty stdout (no permission decision). Cursor: ``{}`` — an explicit
    "no decision", which defers to Cursor's own permission flow. Crucially this
    is *not* ``{"permission": "allow"}``, which would force-approve the call and
    bypass the user's allowlist; the hook's job is only to *block* drift.
    """
    if HARNESS == "cursor":
        print("{}")
    sys.exit(0)


def emit_deny(reason: str) -> None:
    """Block the tool call with an agent/user-readable reason, then exit."""
    if HARNESS == "cursor":
        print(
            json.dumps(
                {
                    "permission": "deny",
                    "agent_message": reason,
                    "user_message": "Blocked by mar scope hook (out of session scope).",
                }
            )
        )
        sys.exit(0)
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)
