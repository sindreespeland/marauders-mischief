"""Harness-specific adapters for installing the framework."""

from __future__ import annotations

from mar.adapters.base import Adapter, MergeStrategy
from mar.adapters.claude_code import ClaudeCodeAdapter
from mar.adapters.cursor import CursorAdapter
from mar.manifest import Manifest

__all__ = [
    "Adapter",
    "ClaudeCodeAdapter",
    "CursorAdapter",
    "MergeStrategy",
    "get_adapter",
    "supported_adapters",
    "validate_manifest",
]


def supported_adapters() -> tuple[str, ...]:
    """Names of the adapters currently shipped with mar."""
    return ("claude", "cursor")


def get_adapter(name: str) -> Adapter:
    """Resolve an adapter by name.

    Raises ValueError if `name` is not a supported adapter. Note `mar init`'s
    `--target` also accepts install *modes* (e.g. `both`) that are not adapters;
    those are resolved in `install.py`, not here.
    """
    if name == "claude":
        return ClaudeCodeAdapter()
    if name == "cursor":
        return CursorAdapter()
    raise ValueError(
        f"unknown adapter {name!r}; supported: {list(supported_adapters())} "
        f"(a codex adapter is coming in a future release)"
    )


def validate_manifest(manifest: Manifest, adapter: Adapter) -> None:
    """Cross-check that every manifest entry is valid for the given adapter.

    Verifies:
    - Each target path is within the adapter's allowed paths.
    - Each `merge` strategy reference resolves to a strategy the adapter provides.
    """
    strategies = adapter.merge_strategies()
    for entry in manifest.files:
        adapter.validate_target(entry.target)
        if entry.merge is not None and entry.merge not in strategies:
            raise ValueError(
                f"manifest entry {entry.source!r} references unknown merge strategy "
                f"{entry.merge!r}; adapter {adapter.name!r} provides: "
                f"{sorted(strategies)}"
            )
