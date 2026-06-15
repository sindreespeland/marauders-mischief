"""Behavioral tests for external-review.py's findings normalizer.

The script is fail-open glue around `codex exec` (not invoked here). The unit
under test is the pure JSON -> markdown normalizer that feeds the refine loop:
its output must mirror review-comments.md's `[severity]` vocabulary so refine
consumes it identically, and it must be robust to malformed codex output (the
external pass must never crash the phase).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "src/mar/framework/scripts/workflow/external-review.py"
)


def _load():
    spec = importlib.util.spec_from_file_location("external_review", _SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_normalize_buckets_by_severity_and_attributes_advisory():
    mod = _load()
    result = {
        "summary": "Two issues found.",
        "findings": [
            {
                "severity": "blocker",
                "file": "a.py",
                "line": "10",
                "issue": "SQLi",
                "recommendation": "parameterize",
            },
            {
                "severity": "nit",
                "file": "b.py",
                "line": "3-5",
                "issue": "naming",
                "recommendation": "rename",
            },
        ],
    }
    md = mod.normalize_findings(result, "gpt-5.5")

    assert "# External review (codex / gpt-5.5)" in md
    assert "Advisory" in md  # must declare it does not gate
    assert "- [blocker] `a.py:10` — SQLi — parameterize" in md
    assert "- [nit] `b.py:3-5` — naming — rename" in md
    # The two unused buckets still render, marked empty.
    assert "_(none)_" in md


def test_normalize_drops_unknown_severity_and_shows_summary_placeholder():
    mod = _load()
    result = {
        "summary": "",
        "findings": [
            {
                "severity": "bogus",
                "file": "x",
                "line": "1",
                "issue": "i",
                "recommendation": "r",
            }
        ],
    }
    md = mod.normalize_findings(result, "gpt-5.5")

    assert "_(no summary returned)_" in md
    assert "bogus" not in md  # unknown severity is silently dropped, no crash


def test_normalize_handles_missing_fields():
    mod = _load()
    # Missing recommendation, and entirely missing findings/summary keys.
    md1 = mod.normalize_findings(
        {"findings": [{"severity": "idea", "file": "x", "line": "1", "issue": "do it"}]},
        "m",
    )
    assert "- [idea] `x:1` — do it" in md1
    assert "do it — " not in md1  # no dangling separator when recommendation absent

    md2 = mod.normalize_findings({}, "m")  # totally empty result must not crash
    assert "# External review (codex / m)" in md2
