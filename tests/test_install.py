"""End-to-end tests for `mar init` / init_repo."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mar import __version__
from mar.install import LOCKFILE_REL, VERSION_FILE_REL, init_repo


def test_init_into_empty_dir_creates_expected_layout(tmp_path: Path) -> None:
    report = init_repo(tmp_path, adapter_name="claude", project_name="testproj")

    assert report.framework_installed > 0
    assert report.scaffolded_created == 6  # brain/* + CLAUDE.md
    assert report.scaffolded_skipped == 0
    assert report.merged_files == 2  # settings.json + .gitignore

    # Framework directories present
    assert (tmp_path / ".claude/agents/research-agent.md").is_file()
    assert (tmp_path / ".claude/commands/mar/session-start.md").is_file()
    assert (tmp_path / "ops/memory/scripts/flush.py").is_file()
    assert (tmp_path / "ops/workflow/scripts/check-scope.py").is_file()

    # Scaffolded files present
    assert (tmp_path / ".brain/CONTEXT.md").is_file()
    assert (tmp_path / ".brain/STATE.md").is_file()
    assert (tmp_path / "CLAUDE.md").is_file()

    # Merged files present
    assert (tmp_path / ".claude/settings.json").is_file()
    assert (tmp_path / ".gitignore").is_file()

    # Lockfile + version pointer
    assert (tmp_path / LOCKFILE_REL).is_file()
    assert (tmp_path / VERSION_FILE_REL).is_file()


def test_init_writes_lockfile_with_framework_and_merged_entries(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="claude", project_name="x")

    lockfile = json.loads((tmp_path / LOCKFILE_REL).read_text())
    assert lockfile["mar_version"] == __version__
    assert lockfile["adapter"] == "claude"
    assert lockfile["manifest_version"] == 1

    files = lockfile["files"]
    # Framework files have a sha256 entry
    assert ".claude/agents/research-agent.md" in files
    assert "sha256" in files[".claude/agents/research-agent.md"]

    # Merged files have a merge name + owned_sha256
    assert ".claude/settings.json" in files
    assert files[".claude/settings.json"]["merge"] == "claude_settings"
    assert files[".claude/settings.json"]["owned_sha256"] is not None

    # Scaffolded files are NOT in the lockfile (user owns them)
    assert ".brain/CONTEXT.md" not in files


def test_init_renders_claude_md_with_project_name(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="claude", project_name="myproject")
    content = (tmp_path / "CLAUDE.md").read_text()
    assert "# myproject" in content


def test_init_defaults_project_name_to_dir_basename(tmp_path: Path) -> None:
    project_dir = tmp_path / "cool-thing"
    project_dir.mkdir()
    init_repo(project_dir, adapter_name="claude")
    content = (project_dir / "CLAUDE.md").read_text()
    assert "# cool-thing" in content


def test_init_preserves_existing_scaffolded_on_second_run(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="claude", project_name="x")
    # User edits CONTEXT.md
    (tmp_path / ".brain/CONTEXT.md").write_text("# My custom project context\n")

    report = init_repo(tmp_path, adapter_name="claude", project_name="x")

    assert report.scaffolded_skipped >= 1
    assert (tmp_path / ".brain/CONTEXT.md").read_text() == "# My custom project context\n"


def test_init_force_overwrites_scaffolded(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="claude", project_name="x")
    (tmp_path / ".brain/CONTEXT.md").write_text("# User content\n")

    report = init_repo(tmp_path, adapter_name="claude", project_name="x", force=True)

    assert report.scaffolded_created >= 6
    assert "User content" not in (tmp_path / ".brain/CONTEXT.md").read_text()


def test_init_merges_user_hooks_into_settings_json(tmp_path: Path) -> None:
    # Pre-existing settings.json with a user-added hook
    settings_dir = tmp_path / ".claude"
    settings_dir.mkdir()
    (settings_dir / "settings.json").write_text(
        json.dumps(
            {
                "hooks": {
                    "SessionStart": [
                        {"type": "command", "command": "echo user-only-hook"},
                    ]
                },
                "permissions": {"allowedTools": ["Read"]},
            },
            indent=2,
        )
    )

    init_repo(tmp_path, adapter_name="claude", project_name="x")

    merged = json.loads((tmp_path / ".claude/settings.json").read_text())
    session_start = merged["hooks"]["SessionStart"]

    # User hook preserved
    assert any(h.get("command") == "echo user-only-hook" for h in session_start)
    # mar hook appended
    assert any("_mar" in h for h in session_start)
    # User permissions preserved
    assert merged["permissions"] == {"allowedTools": ["Read"]}


def test_init_appends_gitignore_managed_block(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("node_modules/\n")
    init_repo(tmp_path, adapter_name="claude", project_name="x")
    gitignore = (tmp_path / ".gitignore").read_text()
    assert "node_modules/" in gitignore
    assert ".mm/lockfile.json" in gitignore
    assert "# >>> mar managed >>>" in gitignore


def test_init_idempotent_for_framework_files(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="claude", project_name="x")
    first = (tmp_path / ".claude/agents/research-agent.md").read_bytes()
    init_repo(tmp_path, adapter_name="claude", project_name="x")
    second = (tmp_path / ".claude/agents/research-agent.md").read_bytes()
    assert first == second


def test_init_rejects_nonexistent_dir(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        init_repo(tmp_path / "does-not-exist", adapter_name="claude")


def test_init_unknown_target_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown target"):
        init_repo(tmp_path, adapter_name="nonsense")


def test_init_target_both_writes_claude_and_cursor_payloads(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="both", project_name="dual")

    # Shared spine + Claude payload (base manifest)
    assert (tmp_path / ".claude/agents/research-agent.md").is_file()
    assert (tmp_path / ".claude/commands/mar/session-start.md").is_file()
    assert (tmp_path / "CLAUDE.md").is_file()
    assert (tmp_path / "ops/workflow/scripts/check-scope.py").is_file()

    # Cursor overlay — commands install flat with a `mar-` prefix (Cursor
    # names commands by filename and has no subdirectory namespace).
    assert (tmp_path / ".cursor/hooks.json").is_file()
    assert (tmp_path / ".cursor/cli.json").is_file()
    assert (tmp_path / ".cursor/commands/mar-session-start.md").is_file()
    assert not (tmp_path / ".cursor/commands/mar").exists()

    lockfile = json.loads((tmp_path / LOCKFILE_REL).read_text())
    assert lockfile["adapter"] == "both"
    assert ".cursor/hooks.json" in lockfile["files"]


def test_cursor_commands_have_frontmatter_stripped(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="both", project_name="dual")

    claude_cmd = (tmp_path / ".claude/commands/mar/session-start.md").read_text()
    cursor_cmd = (tmp_path / ".cursor/commands/mar-session-start.md").read_text()

    # Claude keeps frontmatter; Cursor's copy drops it but keeps the body.
    assert claude_cmd.startswith("---")
    assert not cursor_cmd.startswith("---")
    assert "description:" not in cursor_cmd.splitlines()[0]
    assert "You are starting a new development session" in cursor_cmd


def test_cursor_commands_rewrite_mar_namespace_crossrefs(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="both", project_name="dual")

    # The Claude source references siblings as `/mar:program-start`; Cursor's
    # flat layout means the rendered command must point at `/mar-program-start`.
    claude_cmd = (tmp_path / ".claude/commands/mar/program-yolo.md").read_text()
    cursor_cmd = (tmp_path / ".cursor/commands/mar-program-yolo.md").read_text()

    assert "/mar:program-start" in claude_cmd
    assert "/mar:" not in cursor_cmd
    assert "/mar-program-start" in cursor_cmd


def test_cursor_hooks_reference_shared_ops_scripts(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="both", project_name="dual")
    hooks = json.loads((tmp_path / ".cursor/hooks.json").read_text())
    # Cursor event names, pointing at the same ops/ scripts as the Claude hooks,
    # with the MAR_HARNESS=cursor signal for the I/O shim.
    assert "preToolUse" in hooks["hooks"]
    cmd = hooks["hooks"]["preToolUse"][0]["command"]
    assert "MAR_HARNESS=cursor" in cmd
    assert "ops/workflow/scripts/check-scope.py" in cmd


def test_cursor_hooks_use_real_cursor_events(tmp_path: Path) -> None:
    # Verified live against cursor-agent 2026.06: `sessionEnd` fires in the CLI
    # and carries transcript_path (memory flush); `stop` does NOT fire in -p mode.
    # Hook entries are bare {command} — Cursor's working shape has no `type` key.
    init_repo(tmp_path, adapter_name="both", project_name="dual")
    hooks = json.loads((tmp_path / ".cursor/hooks.json").read_text())["hooks"]
    assert "sessionEnd" in hooks, "memory flush must hang off sessionEnd, not stop"
    assert "stop" not in hooks, "stop does not fire in the cursor CLI"
    assert "session-end.py" in hooks["sessionEnd"][0]["command"]
    for entries in hooks.values():
        for entry in entries:
            assert "type" not in entry, "cursor hook entries are bare {command}"


def test_cursor_session_start_emits_cursor_envelope(tmp_path: Path) -> None:
    # The memory-inject hook must emit Cursor's top-level `additional_context`
    # (verified live to reach the agent) under MAR_HARNESS=cursor, and Claude's
    # `hookSpecificOutput.additionalContext` otherwise. Same context payload.
    init_repo(tmp_path, adapter_name="both", project_name="dual")
    hook = tmp_path / "ops/memory/hooks/session-start.py"

    def run(harness_env: dict[str, str]) -> dict:
        proc = subprocess.run(
            [sys.executable, str(hook)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            env={"PATH": os.environ.get("PATH", ""), **harness_env},
        )
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout)

    cursor_out = run({"MAR_HARNESS": "cursor"})
    assert "additional_context" in cursor_out
    assert "hookSpecificOutput" not in cursor_out

    claude_out = run({})
    assert claude_out["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    # Both harnesses inject the same context string — only the envelope differs.
    assert cursor_out["additional_context"] == claude_out["hookSpecificOutput"]["additionalContext"]


def test_cursor_cli_json_has_no_version_key(tmp_path: Path) -> None:
    # Cursor's project-config schema (.cursor/cli.json) REJECTS a top-level
    # `version` key ("Unrecognized key(s)"), unlike the hooks schema which
    # requires one. A stray `version` here makes cursor-agent refuse to start.
    init_repo(tmp_path, adapter_name="both", project_name="dual")
    cli = json.loads((tmp_path / ".cursor/cli.json").read_text())
    assert "version" not in cli, "cursor cli.json must not carry a `version` key"
    assert "permissions" in cli
    # The hooks schema is different — it legitimately keeps `version`.
    hooks = json.loads((tmp_path / ".cursor/hooks.json").read_text())
    assert hooks.get("version") == 1


def test_reinit_prunes_framework_orphans(tmp_path: Path) -> None:
    # Simulate: a prior version shipped a framework file the current manifest no
    # longer does. Re-init must delete it (clean update), and tidy the empty dir.
    init_repo(tmp_path, adapter_name="claude")
    orphan_rel = ".claude/commands/mar/_old_removed_cmd.md"
    orphan = tmp_path / orphan_rel
    orphan.write_text("stale framework file from v0")
    stray_dir = tmp_path / ".claude/commands/legacy"
    stray_dir.mkdir(parents=True)
    stray_rel = ".claude/commands/legacy/gone.md"
    (tmp_path / stray_rel).write_text("stale")

    lf = tmp_path / LOCKFILE_REL
    data = json.loads(lf.read_text())
    data["files"][orphan_rel] = {"source": "commands/_old.md", "sha256": "deadbeef"}
    data["files"][stray_rel] = {"source": "commands/gone.md", "sha256": "cafe"}
    lf.write_text(json.dumps(data))

    report = init_repo(tmp_path, adapter_name="claude")

    assert not orphan.exists(), "orphan framework file should be pruned on re-init"
    assert not (tmp_path / stray_rel).exists()
    assert not stray_dir.exists(), "emptied directory should be tidied"
    assert report.pruned >= 2
    assert orphan_rel in report.pruned_paths


def test_reinit_never_prunes_scaffolded_or_merged(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="claude")
    # Scaffolded, user-owned — must survive re-init and keep user edits.
    claude_md = tmp_path / "CLAUDE.md"
    claude_md.write_text("MY HAND-EDITED CONSTITUTION")

    # A merged entry that's somehow no longer in the manifest must NOT be deleted
    # (user-owned shared file). Forge one in the lockfile + on disk.
    lf = tmp_path / LOCKFILE_REL
    data = json.loads(lf.read_text())
    data["files"][".gitignore.legacy"] = {
        "source": "x",
        "merge": "gitignore",
        "owned_sha256": "abc",
    }
    lf.write_text(json.dumps(data))
    (tmp_path / ".gitignore.legacy").write_text("user shared file")

    init_repo(tmp_path, adapter_name="claude")

    assert claude_md.read_text() == "MY HAND-EDITED CONSTITUTION"
    assert (tmp_path / ".gitignore.legacy").exists(), "merged/user files are never pruned"


def test_init_target_cursor_lays_down_shared_base(tmp_path: Path) -> None:
    # Cursor reads .claude/agents/ + CLAUDE.md, so a cursor install still needs them.
    init_repo(tmp_path, adapter_name="cursor", project_name="c")
    assert (tmp_path / ".claude/agents/research-agent.md").is_file()
    assert (tmp_path / "CLAUDE.md").is_file()
    assert (tmp_path / ".cursor/hooks.json").is_file()


# ---------------------------------------------------------------------------
# --models profiles (best-of-breed → native .cursor/agents/ emission)
# ---------------------------------------------------------------------------


def test_best_of_breed_emits_native_cursor_agents(tmp_path: Path) -> None:
    from mar import framework_root

    init_repo(tmp_path, adapter_name="both", project_name="bob", models="best-of-breed")

    agents_dir = tmp_path / ".cursor/agents"
    shipped = sorted(p.name for p in (framework_root() / "agents").glob("*.md"))
    emitted = sorted(p.name for p in agents_dir.glob("*.md"))
    assert emitted == shipped, "every shared agent must be emitted natively"

    # The shared spine copy is untouched — Cursor prefers .cursor/agents/ on
    # name conflict, Claude Code keeps reading the Anthropic frontmatter.
    assert "claude-fable-5" in (tmp_path / ".claude/agents/execute-step-agent.md").read_text()

    lockfile = json.loads((tmp_path / LOCKFILE_REL).read_text())
    assert lockfile["models"] == "best-of-breed"
    assert ".cursor/agents/execute-step-agent.md" in lockfile["files"]


def test_best_of_breed_frontmatter_rewrite(tmp_path: Path) -> None:
    import yaml

    init_repo(tmp_path, adapter_name="cursor", models="best-of-breed")

    def frontmatter(name: str) -> dict:
        text = (tmp_path / ".cursor/agents" / name).read_text()
        block = text.split("---")[1]
        return yaml.safe_load(block)

    # Cross-vendor pick: plain slug, effort dropped (no Cursor analog).
    skeptic = frontmatter("meta-plan-skeptic-agent.md")
    assert skeptic["model"] == "gpt-5.6-sol"
    assert "effort" not in skeptic
    assert "tools" not in skeptic, "Claude-only tools allowlist must be dropped"
    assert skeptic["name"] == "meta-plan-skeptic-agent"
    assert skeptic["description"]

    # Anthropic pick: effort folds into Cursor's bracket notation.
    strategist = frontmatter("meta-plan-strategist-agent.md")
    assert strategist["model"] == "claude-fable-5[effort=xhigh]"

    # Build lane on Sol; everything non-apex, non-verification mirrors the
    # Claude Code lane on Opus 4.8 with its effort tuning carried through
    # (Composer and Gemini were rejected — three models total in the profile).
    assert frontmatter("execute-step-agent.md")["model"] == "gpt-5.6-sol"
    assert frontmatter("test-runner-unit.md")["model"] == "claude-opus-4-8[effort=low]"
    assert frontmatter("domain-research-agent.md")["model"] == "claude-opus-4-8[effort=medium]"

    # The whole profile draws from exactly three models.
    import re

    from mar import framework_root

    profile = yaml.safe_load((framework_root() / "models/best-of-breed.yaml").read_text())
    bases = {re.sub(r"\[.*\]$", "", m) for m in profile["agents"].values()}
    assert bases == {"claude-fable-5", "claude-opus-4-8", "gpt-5.6-sol"}


def test_anthropic_profile_emits_no_cursor_agents(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="both", models="anthropic")
    assert not (tmp_path / ".cursor/agents").exists()
    lockfile = json.loads((tmp_path / LOCKFILE_REL).read_text())
    assert lockfile["models"] == "anthropic"


def test_best_of_breed_requires_cursor_target(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Cursor-only"):
        init_repo(tmp_path, adapter_name="claude", models="best-of-breed")


def test_unknown_models_profile_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown models profile"):
        init_repo(tmp_path, adapter_name="both", models="budget")


def test_profile_switch_prunes_emitted_agents(tmp_path: Path) -> None:
    init_repo(tmp_path, adapter_name="both", models="best-of-breed")
    assert (tmp_path / ".cursor/agents/review-agent.md").is_file()

    report = init_repo(tmp_path, adapter_name="both", models="anthropic")
    assert not (tmp_path / ".cursor/agents").exists(), (
        "switching back to the anthropic profile must prune the emitted agents"
    )
    assert report.pruned == 30


def test_model_profile_and_agents_manifest_stay_in_sync() -> None:
    """Every shipped agent has a profile-map entry and a manifest entry.

    Mirrors the CLAUDE.md invariant that framework files and manifests never
    drift: an agent added under framework/agents/ must appear in BOTH
    models/best-of-breed.yaml and manifest.cursor.agents.yaml.
    """
    import yaml

    from mar import framework_root
    from mar.manifest import Manifest

    root = framework_root()
    agent_names = {p.stem for p in (root / "agents").glob("*.md")}

    profile = yaml.safe_load((root / "models/best-of-breed.yaml").read_text())
    assert set(profile["agents"]) == agent_names

    manifest = Manifest.load(root / "manifest.cursor.agents.yaml")
    assert {Path(e.source).stem for e in manifest.files} == agent_names
    assert all(e.target == f".cursor/agents/{Path(e.source).name}" for e in manifest.files)
