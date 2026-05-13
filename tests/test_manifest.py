"""Tests for the manifest schema."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from mar.manifest import (
    MANIFEST_VERSION,
    FileClass,
    FileEntry,
    Manifest,
    Renderer,
)


def _write_manifest(tmp_path: Path, raw: dict) -> Path:
    manifest_path = tmp_path / "manifest.yaml"
    manifest_path.write_text(yaml.safe_dump(raw))
    return manifest_path


def test_load_minimal_manifest(tmp_path: Path) -> None:
    raw = {
        "manifest_version": 1,
        "files": [
            {"source": "a.md", "target": ".claude/a.md", "class": "framework"},
        ],
    }
    manifest = Manifest.load(_write_manifest(tmp_path, raw))
    assert manifest.manifest_version == 1
    assert len(manifest.files) == 1
    assert manifest.files[0].klass is FileClass.FRAMEWORK
    assert manifest.files[0].renderer is Renderer.COPY


def test_load_jinja_scaffolded(tmp_path: Path) -> None:
    raw = {
        "manifest_version": 1,
        "files": [
            {
                "source": "CLAUDE.md.j2",
                "target": "CLAUDE.md",
                "class": "scaffolded",
                "renderer": "jinja",
            },
        ],
    }
    manifest = Manifest.load(_write_manifest(tmp_path, raw))
    assert manifest.files[0].renderer is Renderer.JINJA
    assert manifest.files[0].klass is FileClass.SCAFFOLDED


def test_merged_requires_merge_strategy(tmp_path: Path) -> None:
    raw = {
        "manifest_version": 1,
        "files": [
            {
                "source": "settings.json",
                "target": ".claude/settings.json",
                "class": "merged",
            },
        ],
    }
    with pytest.raises(ValueError, match="requires a 'merge' strategy"):
        Manifest.load(_write_manifest(tmp_path, raw))


def test_merge_only_on_merged_class(tmp_path: Path) -> None:
    raw = {
        "manifest_version": 1,
        "files": [
            {
                "source": "a.md",
                "target": "a.md",
                "class": "framework",
                "merge": "claude_settings",
            },
        ],
    }
    with pytest.raises(ValueError, match="declares 'merge' but is not class=merged"):
        Manifest.load(_write_manifest(tmp_path, raw))


def test_duplicate_targets_rejected(tmp_path: Path) -> None:
    raw = {
        "manifest_version": 1,
        "files": [
            {"source": "a.md", "target": "x.md", "class": "framework"},
            {"source": "b.md", "target": "x.md", "class": "framework"},
        ],
    }
    with pytest.raises(ValueError, match="duplicate target"):
        Manifest.load(_write_manifest(tmp_path, raw))


def test_unknown_manifest_version_rejected(tmp_path: Path) -> None:
    raw = {"manifest_version": 999, "files": []}
    with pytest.raises(ValueError, match="unsupported manifest_version"):
        Manifest.load(_write_manifest(tmp_path, raw))


def test_unknown_class_rejected(tmp_path: Path) -> None:
    raw = {
        "manifest_version": 1,
        "files": [
            {"source": "a.md", "target": "a.md", "class": "nonsense"},
        ],
    }
    with pytest.raises(ValueError):
        Manifest.load(_write_manifest(tmp_path, raw))


def test_missing_required_key_reports_index(tmp_path: Path) -> None:
    raw = {
        "manifest_version": 1,
        "files": [
            {"source": "a.md", "target": "a.md", "class": "framework"},
            {"source": "b.md", "class": "framework"},  # missing target
        ],
    }
    with pytest.raises(ValueError, match=r"files\[1\] missing required key"):
        Manifest.load(_write_manifest(tmp_path, raw))


def test_files_must_be_list(tmp_path: Path) -> None:
    raw = {"manifest_version": 1, "files": "not a list"}
    with pytest.raises(ValueError, match="'files' must be a list"):
        Manifest.load(_write_manifest(tmp_path, raw))


def test_by_target_returns_index() -> None:
    files = (
        FileEntry(source="a.md", target=".claude/a.md", klass=FileClass.FRAMEWORK),
        FileEntry(source="b.md", target=".claude/b.md", klass=FileClass.FRAMEWORK),
    )
    manifest = Manifest(manifest_version=MANIFEST_VERSION, files=files)
    index = manifest.by_target()
    assert ".claude/a.md" in index
    assert index[".claude/a.md"].source == "a.md"


def test_by_class_filters_correctly() -> None:
    files = (
        FileEntry(source="a.md", target="a.md", klass=FileClass.FRAMEWORK),
        FileEntry(source="b.md", target="b.md", klass=FileClass.SCAFFOLDED),
        FileEntry(
            source="c.json",
            target="c.json",
            klass=FileClass.MERGED,
            merge="some_strategy",
        ),
    )
    manifest = Manifest(manifest_version=MANIFEST_VERSION, files=files)
    assert len(manifest.by_class(FileClass.FRAMEWORK)) == 1
    assert len(manifest.by_class(FileClass.SCAFFOLDED)) == 1
    assert len(manifest.by_class(FileClass.MERGED)) == 1


def test_shipped_framework_manifest_parses() -> None:
    """The bundled framework/manifest.yaml must parse cleanly."""
    from mar import framework_root

    manifest_path = framework_root() / "manifest.yaml"
    if not manifest_path.exists():
        pytest.skip("framework/manifest.yaml not present")
    manifest = Manifest.load(manifest_path)
    assert manifest.manifest_version == MANIFEST_VERSION
    assert len(manifest.files) > 0
    # No duplicate sources (sanity check beyond duplicate-target enforcement)
    sources = [e.source for e in manifest.files]
    assert len(sources) == len(set(sources)), "duplicate source paths in manifest"


def test_shipped_manifest_sources_all_exist() -> None:
    """Every manifest entry's source file must exist in the bundled framework."""
    from mar import framework_root

    root = framework_root()
    manifest_path = root / "manifest.yaml"
    if not manifest_path.exists():
        pytest.skip("framework/manifest.yaml not present")
    manifest = Manifest.load(manifest_path)
    missing = [e.source for e in manifest.files if not (root / e.source).exists()]
    assert not missing, f"manifest references {len(missing)} missing sources: {missing[:5]}..."
