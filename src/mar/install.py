"""Implementation of `mar init` — scaffold the framework into a target repo."""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jinja2 import Template

from mar import __version__, framework_root
from mar.adapters import Adapter, get_adapter, validate_manifest
from mar.manifest import FileClass, FileEntry, Manifest, Renderer

LOCKFILE_REL = Path(".mm/lockfile.json")
VERSION_FILE_REL = Path(".mm/version")

#: Install modes for `mar init --target`. A mode is an ordered list of
#: (manifest file, adapter name) layers installed in sequence. `cursor` and
#: `both` both lay down the full Claude base first — Cursor natively reads
#: `CLAUDE.md` + `.claude/agents/`, and the remaining `.claude/` files are
#: harmless under Cursor — then add the `.cursor/` overlay on top. (Pruning the
#: Claude-only files for a leaner cursor-only install is a future refinement.)
INSTALL_MODES: dict[str, tuple[tuple[str, str], ...]] = {
    "claude": (("manifest.yaml", "claude"),),
    "cursor": (("manifest.yaml", "claude"), ("manifest.cursor.yaml", "cursor")),
    "both": (("manifest.yaml", "claude"), ("manifest.cursor.yaml", "cursor")),
}


@dataclass
class InstallReport:
    """Summary of what `init_repo` did."""

    framework_installed: int = 0
    scaffolded_created: int = 0
    scaffolded_skipped: int = 0
    merged_files: int = 0
    pruned: int = 0
    skipped_paths: list[str] = field(default_factory=list)
    pruned_paths: list[str] = field(default_factory=list)


def init_repo(
    target_dir: Path,
    adapter_name: str = "claude",
    force: bool = False,
    project_name: str | None = None,
) -> InstallReport:
    """Scaffold the framework into `target_dir`.

    Args:
        target_dir: Absolute path to the consumer repo root.
        adapter_name: Install mode / target — one of `claude`, `cursor`, `both`
            (see INSTALL_MODES). `both` is the dual-install (Claude + Cursor).
        force: If True, overwrite scaffolded files even when present.
        project_name: Substituted into Jinja templates. Defaults to the
            target directory's basename.

    Returns:
        InstallReport summarizing the install.
    """
    target_dir = target_dir.resolve()
    if not target_dir.exists():
        raise FileNotFoundError(f"target dir does not exist: {target_dir}")
    if not target_dir.is_dir():
        raise NotADirectoryError(f"target is not a directory: {target_dir}")

    if adapter_name not in INSTALL_MODES:
        raise ValueError(
            f"unknown target {adapter_name!r}; supported: {sorted(INSTALL_MODES)}"
        )

    root = framework_root()
    context: dict[str, Any] = {
        "project_name": project_name or target_dir.name,
        "target_adapter": adapter_name,
        "mar_version": __version__,
    }

    report = InstallReport()
    lockfile_entries: dict[str, dict[str, Any]] = {}
    all_targets: set[str] = set()
    last_manifest: Manifest | None = None

    for manifest_file, layer_adapter_name in INSTALL_MODES[adapter_name]:
        manifest = Manifest.load(root / manifest_file)
        adapter = get_adapter(layer_adapter_name)
        validate_manifest(manifest, adapter)
        _install_manifest(
            manifest, adapter, root, target_dir, force, context, report, lockfile_entries
        )
        all_targets.update(entry.target for entry in manifest.files)
        last_manifest = manifest

    assert last_manifest is not None  # every mode has at least one layer
    # Re-init = update: drop framework files a prior version shipped but the
    # current manifest no longer does (renamed/removed). Must run before the new
    # lockfile is written so it can read the old one.
    _prune_orphans(target_dir, all_targets, report)
    _write_lockfile(target_dir, last_manifest, adapter_name, lockfile_entries)
    _write_version_pointer(target_dir)

    return report


def _install_manifest(
    manifest: Manifest,
    adapter: Adapter,
    root: Path,
    target_dir: Path,
    force: bool,
    context: dict[str, Any],
    report: InstallReport,
    lockfile_entries: dict[str, dict[str, Any]],
) -> None:
    """Install one manifest layer, accumulating into `report`/`lockfile_entries`."""
    for entry in manifest.files:
        source_path = root / entry.source
        target_path = target_dir / entry.target

        if entry.klass is FileClass.FRAMEWORK:
            _install_file(source_path, target_path, entry, context)
            lockfile_entries[entry.target] = {
                "source": entry.source,
                "sha256": _sha256_file(target_path),
            }
            report.framework_installed += 1

        elif entry.klass is FileClass.SCAFFOLDED:
            if target_path.exists() and not force:
                report.scaffolded_skipped += 1
                report.skipped_paths.append(entry.target)
                continue
            _install_file(source_path, target_path, entry, context)
            report.scaffolded_created += 1

        elif entry.klass is FileClass.MERGED:
            _install_merged_file(source_path, target_path, entry, adapter, context)
            owned_hash = _owned_sha256(target_path, entry, adapter)
            lockfile_entries[entry.target] = {
                "source": entry.source,
                "merge": entry.merge,
                "owned_sha256": owned_hash,
            }
            report.merged_files += 1


def _install_file(
    source: Path,
    target: Path,
    entry: FileEntry,
    context: dict[str, Any],
) -> None:
    """Copy or render `source` into `target`."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if entry.renderer is Renderer.JINJA:
        template_text = source.read_text(encoding="utf-8")
        rendered = Template(template_text).render(**context)
        target.write_text(rendered, encoding="utf-8")
    elif entry.renderer is Renderer.STRIP_FRONTMATTER:
        target.write_text(
            _strip_frontmatter(source.read_text(encoding="utf-8")), encoding="utf-8"
        )
    elif entry.renderer is Renderer.CURSOR_COMMAND:
        target.write_text(
            _render_cursor_command(source.read_text(encoding="utf-8")), encoding="utf-8"
        )
    else:
        shutil.copy2(source, target)


def _strip_frontmatter(text: str) -> str:
    """Remove a leading YAML frontmatter block (``---`` … ``---``).

    Returns the body unchanged when no frontmatter is present. Used to derive
    Cursor's plain-markdown commands from the Claude command sources.
    """
    if not text.startswith("---"):
        return text
    lines = text.splitlines(keepends=True)
    for i in range(1, len(lines)):
        if lines[i].rstrip("\n") == "---":
            body = "".join(lines[i + 1 :])
            return body.lstrip("\n")
    return text  # unterminated frontmatter — leave as-is


def _render_cursor_command(text: str) -> str:
    """Derive a Cursor slash command from a shared Claude command source.

    Strips the leading frontmatter block (Cursor commands are plain markdown),
    then rewrites Claude's `/mar:<name>` cross-references to Cursor's flat
    `/mar-<name>` form — matching where `manifest.cursor.yaml` installs them
    (`.cursor/commands/mar-<name>.md`). Cursor names a command by its filename
    and has no `:`-namespace, so the in-body references must track the prefix.
    """
    return _strip_frontmatter(text).replace("/mar:", "/mar-")


def _install_merged_file(
    source: Path,
    target: Path,
    entry: FileEntry,
    adapter: Adapter,
    context: dict[str, Any],
) -> None:
    """Combine `source` content with existing target via the adapter's strategy."""
    assert entry.merge is not None  # invariant guaranteed by manifest validation
    strategy = adapter.merge_strategies()[entry.merge]

    existing = target.read_text(encoding="utf-8") if target.exists() else None
    framework_text = source.read_text(encoding="utf-8")
    merged = strategy.merge(existing, framework_text, context)

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(merged, encoding="utf-8")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _owned_sha256(path: Path, entry: FileEntry, adapter: Adapter) -> str | None:
    """SHA256 of just the mar-owned portion of a merged file (or None)."""
    assert entry.merge is not None
    strategy = adapter.merge_strategies()[entry.merge]
    owned = strategy.extract_owned(path.read_text(encoding="utf-8"))
    if owned is None:
        return None
    return hashlib.sha256(owned.encode("utf-8")).hexdigest()


def _write_lockfile(
    target_dir: Path,
    manifest: Manifest,
    adapter_name: str,
    entries: dict[str, dict[str, Any]],
) -> None:
    lockfile_path = target_dir / LOCKFILE_REL
    lockfile_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "mar_version": __version__,
        "manifest_version": manifest.manifest_version,
        "adapter": adapter_name,
        "files": entries,
    }
    lockfile_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _write_version_pointer(target_dir: Path) -> None:
    version_path = target_dir / VERSION_FILE_REL
    version_path.parent.mkdir(parents=True, exist_ok=True)
    version_path.write_text(__version__ + "\n")


def _prune_orphans(target_dir: Path, current_targets: set[str], report: InstallReport) -> None:
    """Delete framework files a prior install wrote that the current manifest no
    longer ships, so re-running `mar init` is a *clean* update (no stale files
    lingering after a rename/removal — e.g. the Cursor command-layout change).

    Safety boundaries:
      - Only the existing `.mm/lockfile.json` is consulted; a fresh install (no
        lockfile) prunes nothing.
      - Only **framework**-class entries are pruned (they carry `sha256` and no
        `merge`). Scaffolded files are never lockfile-tracked, and merged files
        (`.gitignore`, `settings.json`) are user-owned shared surfaces — never
        deleted, even if dropped from the manifest.
      - A target still shipped by *any* layer of the current install is kept.
    """
    lockfile_path = target_dir / LOCKFILE_REL
    if not lockfile_path.exists():
        return
    try:
        old_files = json.loads(lockfile_path.read_text()).get("files", {})
    except (OSError, json.JSONDecodeError, ValueError):
        return  # unreadable lockfile → prune nothing rather than risk a bad delete

    for target, meta in old_files.items():
        if target in current_targets:
            continue
        if not isinstance(meta, dict) or "sha256" not in meta or "merge" in meta:
            continue  # not a framework entry — leave scaffolded/merged alone
        path = target_dir / target
        if path.is_file():
            path.unlink()
            report.pruned += 1
            report.pruned_paths.append(target)
            _prune_empty_dirs(path.parent, target_dir)


def _prune_empty_dirs(start: Path, stop: Path) -> None:
    """Remove now-empty directories upward from `start`, never past `stop`."""
    current = start
    try:
        while current != stop and current.is_dir() and not any(current.iterdir()):
            current.rmdir()
            current = current.parent
    except OSError:
        pass
