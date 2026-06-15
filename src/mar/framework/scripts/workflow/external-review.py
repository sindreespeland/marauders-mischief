#!/usr/bin/env python3
"""Optional cross-model review pass (v1) — an independent Codex (GPT-5.5) reviewer.

Shipped into consumer repos at ``ops/workflow/scripts/external-review.py`` and
invoked by the ``/mar:ship`` orchestrator at Stage 5, round 1, alongside the
native Claude ``review-agent`` + ``tester-agent``.

**Why it exists.** mar's strongest verifier is a fresh-context reviewer that is a
*different model* than the builder. The native ``review-agent`` already provides
fresh *context*; this provides a fresh *model*. Codex reviews the same phase diff
independently and writes its findings to ``external-review.md`` in the same
``[blocker]/[must-fix]/[nit]/[idea]`` vocabulary the refine loop already consumes.

**The two contracts that make it safe to bolt on:**

1. **Fail-open, always.** This script *always* exits 0. If the feature is off,
   ``codex`` is absent/unauthed, the diff is empty, or codex errors/times out, it
   writes a status line and returns — never failing the phase. The native Claude
   review always ran, so it is the backup by construction.

2. **Advisory, never gating.** The orchestrator feeds ``external-review.md`` to
   ``refine-agent`` as an extra source (like ``user-comments.md``), but its
   findings are NOT counted toward the Stage-5 review gate or the
   ``[blocker]+[must-fix]`` regression count. Codex is non-deterministic and has
   no round-2+ acknowledgement pass, so counting it would oscillate the regression
   count and trigger false ``refine-regression-wall`` reverts. Keeping it off the
   counted path means a flaky external tool can never wedge an autonomous run.

**Configuration (read at runtime on every invocation — never fixed at install):**

- ``MAR_EXTERNAL_REVIEW``        — ``codex`` enables the pass; unset/anything else = off.
- ``MAR_EXTERNAL_REVIEW_MODEL``  — model id (default ``gpt-5.5``).
- ``MAR_EXTERNAL_REVIEW_EFFORT`` — reasoning effort: ``minimal|low|medium|high|xhigh``
                                   (default ``high``; ``xhigh`` is model-dependent —
                                   it may be rejected, which degrades to a no-op).
- ``MAR_EXTERNAL_REVIEW_TIMEOUT``— hard timeout in seconds (default ``300``).

Codex auth is whatever the inherited environment provides (``OPENAI_API_KEY`` /
``CODEX_API_KEY`` / a prior ``codex login``); this script does not manage it.

Stdlib + ``git`` + ``gh`` + ``codex`` on PATH. No third-party deps.

Usage:
    external-review.py --session <id> --phase <id> [--pr <n>] [--base <ref>]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Category vocabulary — must match review-agent.md / review-comments.md.template.
CATEGORIES = ("blocker", "must-fix", "nit", "idea")

DEFAULT_MODEL = "gpt-5.5"
DEFAULT_EFFORT = "high"
DEFAULT_TIMEOUT = 300

# Soft cap on the diff we feed to codex; pathological diffs get truncated with a
# marker rather than blowing up the prompt. Generous — most phase diffs are tiny.
MAX_DIFF_CHARS = 500_000


def _status(msg: str) -> None:
    """Emit the single status line the orchestrator surfaces in the Stage-5 summary.

    The ``ran`` / ``skipped`` / ``error`` prefix lets the orchestrator report
    honestly whether the external pass happened — no silent skips.
    """
    print(f"[external-review] {msg}")


def _run(cmd: list[str], **kw: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)  # type: ignore[arg-type]


def _repo_root() -> Path | None:
    proc = _run(["git", "rev-parse", "--show-toplevel"])
    if proc.returncode != 0:
        return None
    return Path(proc.stdout.strip())


def _read_optional(path: Path) -> str:
    """Read a file if present; empty string otherwise. Contract inputs are optional."""
    try:
        return path.read_text()
    except OSError:
        return ""


def _get_diff(pr: str | None, base: str | None) -> str:
    """Resolve the phase diff, preferring the PR (matches what review-agent reads).

    Falls back to ``git diff <base>..HEAD`` when no PR is available or ``gh`` fails.
    Returns "" if neither path yields a diff (caller degrades to a no-op).
    """
    if pr:
        proc = _run(["gh", "pr", "diff", pr])
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout
    if base:
        proc = _run(["git", "diff", f"{base}..HEAD"])
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout
    return ""


def _build_schema() -> dict:
    """JSON Schema forcing codex's final message into mar's findings vocabulary.

    ``--output-schema`` enforces this server-side, so the script just formats the
    result — no free-text parsing, no second LLM normalization pass.
    """
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["summary", "findings"],
        "properties": {
            "summary": {
                "type": "string",
                "description": "One-paragraph overall assessment of the diff.",
            },
            "findings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["severity", "file", "line", "issue", "recommendation"],
                    "properties": {
                        "severity": {"type": "string", "enum": list(CATEGORIES)},
                        "file": {"type": "string", "description": "Repo-relative path."},
                        "line": {
                            "type": "string",
                            "description": "Line or line-range, e.g. '47' or '47-52'.",
                        },
                        "issue": {"type": "string"},
                        "recommendation": {"type": "string"},
                    },
                },
            },
        },
    }


def _build_prompt(plan: str, deviations: str, diff: str) -> str:
    """Assemble the review prompt: contract + deviations + diff + the category rubric.

    The rubric and anti-spin rules mirror review-agent.md so codex categorizes on
    the same scale the refine loop expects — not its own taste.
    """
    parts = [
        "You are an independent, read-only code reviewer for one phase of a build.",
        "A *different* model already wrote this code; your value is a fresh, skeptical",
        "second opinion. Review the diff against the phase contract and report findings",
        "as JSON matching the provided schema. Do not edit anything.",
        "",
        "## Category rubric (use exactly one per finding)",
        "- blocker  — production breakage, security flaw, data loss, contract violation. Cannot ship.",
        "- must-fix — wrong behavior in declared scope, missing Definition-of-Done item, broken test.",
        "- nit      — style, naming, minor refactor; correctness unaffected. Optional.",
        "- idea     — out-of-scope improvement / future work. Not for this PR.",
        "",
        "## Anti-spin rules",
        "- Do NOT escalate to blocker/must-fix on taste. 'I'd use library X' / 'better name' = nit or idea.",
        "- An uncovered edge case is must-fix only if it's in the plan's scope; otherwise idea.",
        "- Cite file:line for every finding. No naked claims.",
        "",
    ]
    if plan.strip():
        parts += ["## Phase contract (plan.md)", plan.strip(), ""]
    if deviations.strip():
        parts += ["## Implementer deviations (deviations.md)", deviations.strip(), ""]
    parts += ["## Diff under review", "```diff", diff.rstrip(), "```", ""]
    parts += ["Now return ONLY the JSON object the schema requires."]
    return "\n".join(parts)


def _run_codex(
    prompt: str, schema: dict, model: str, effort: str, timeout: int
) -> dict | None:
    """Invoke ``codex exec`` read-only with a forced output schema.

    Returns the parsed structured result, or None on any failure (the caller has
    already-logged context for which failure). Never raises.
    """
    with tempfile.TemporaryDirectory() as tmp:
        schema_path = Path(tmp) / "schema.json"
        result_path = Path(tmp) / "result.json"
        schema_path.write_text(json.dumps(schema))

        # `-a never` is a GLOBAL flag and must precede the `exec` subcommand.
        cmd = [
            "codex",
            "-a",
            "never",
            "exec",
            "--model",
            model,
            "-c",
            f"model_reasoning_effort={effort}",
            "--sandbox",
            "read-only",
            "--output-schema",
            str(schema_path),
            "--output-last-message",
            str(result_path),
            "-",  # read prompt from stdin
        ]
        try:
            proc = subprocess.run(
                cmd, input=prompt, capture_output=True, text=True, timeout=timeout
            )
        except subprocess.TimeoutExpired:
            _status(f"skipped: codex timed out after {timeout}s")
            return None
        except OSError as exc:
            _status(f"skipped: could not launch codex ({exc})")
            return None

        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()
            hint = tail[-1] if tail else f"exit {proc.returncode}"
            _status(f"skipped: codex error ({hint})")
            return None

        raw = _read_optional(result_path).strip()
        if not raw:
            _status("skipped: codex produced no structured output")
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            _status("skipped: codex output was not valid JSON")
            return None


def normalize_findings(result: dict, model: str) -> str:
    """Render codex's structured result into review-comments-style markdown.

    Pure function (no I/O) so it is unit-testable without invoking codex. Output
    mirrors review-comments.md.template's ``### [severity]`` sections so refine
    consumes it identically — but is clearly attributed as the external pass and
    states up front that it is advisory.
    """
    findings = result.get("findings") or []
    summary = (result.get("summary") or "").strip()

    buckets: dict[str, list[dict]] = {c: [] for c in CATEGORIES}
    for f in findings:
        sev = str(f.get("severity", "")).strip().lower()
        if sev in buckets:
            buckets[sev].append(f)

    counts = {c: len(buckets[c]) for c in CATEGORIES}
    lines: list[str] = [
        f"# External review (codex / {model})",
        "",
        "Independent cross-model review pass. **Advisory** — refine consumes these",
        "findings, but they do NOT gate the phase or count toward review regression.",
        "Source of truth for the gate remains `review-comments.md` (Claude).",
        "",
        "## Summary",
        "",
        summary or "_(no summary returned)_",
        "",
        "## Findings",
        "",
        "Counts — "
        + ", ".join(f"{c}: {counts[c]}" for c in CATEGORIES),
        "",
    ]

    headers = {
        "blocker": "### `[blocker]` — production breakage, security, data loss, contract violation",
        "must-fix": "### `[must-fix]` — wrong behavior in scope, missing DoD item, broken test",
        "nit": "### `[nit]` — style, naming, minor refactor (correctness unaffected)",
        "idea": "### `[idea]` — out-of-scope improvement, future work",
    }
    for cat in CATEGORIES:
        lines.append(headers[cat])
        lines.append("")
        if not buckets[cat]:
            lines.append("_(none)_")
            lines.append("")
            continue
        for f in buckets[cat]:
            loc = f"`{f.get('file', '?')}:{f.get('line', '?')}`"
            issue = str(f.get("issue", "")).strip()
            rec = str(f.get("recommendation", "")).strip()
            tail = f" — {rec}" if rec else ""
            lines.append(f"- [{cat}] {loc} — {issue}{tail}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    """Always returns 0 — the external pass is additive and must never fail a phase."""
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--session", required=True)
    ap.add_argument("--phase", required=True)
    ap.add_argument("--pr", default=None)
    ap.add_argument("--base", default=None)
    args = ap.parse_args()

    # 1. Feature gate (read fresh every run — togglable at any time).
    if os.environ.get("MAR_EXTERNAL_REVIEW") != "codex":
        _status("off (MAR_EXTERNAL_REVIEW != codex)")
        return 0

    # 2. Tool availability.
    if shutil.which("codex") is None:
        _status("skipped: codex not on PATH")
        return 0

    root = _repo_root()
    if root is None:
        _status("skipped: not in a git repository")
        return 0

    phase_dir = root / "sessions" / "active" / args.session / "phases" / args.phase
    if not phase_dir.is_dir():
        _status(f"skipped: phase dir not found ({phase_dir})")
        return 0

    # 3. Resolve the diff under review.
    diff = _get_diff(args.pr, args.base)
    if not diff.strip():
        _status("skipped: empty or unavailable diff")
        return 0
    if len(diff) > MAX_DIFF_CHARS:
        diff = diff[:MAX_DIFF_CHARS] + "\n... [diff truncated for review] ...\n"

    model = os.environ.get("MAR_EXTERNAL_REVIEW_MODEL", DEFAULT_MODEL)
    effort = os.environ.get("MAR_EXTERNAL_REVIEW_EFFORT", DEFAULT_EFFORT)
    try:
        timeout = int(os.environ.get("MAR_EXTERNAL_REVIEW_TIMEOUT", DEFAULT_TIMEOUT))
    except ValueError:
        timeout = DEFAULT_TIMEOUT

    plan = _read_optional(phase_dir / "plan.md")
    deviations = _read_optional(phase_dir / "deviations.md")
    prompt = _build_prompt(plan, deviations, diff)

    # 4. Run codex (read-only, schema-forced). None on any failure (already logged).
    result = _run_codex(prompt, _build_schema(), model, effort, timeout)
    if result is None:
        return 0

    # 5. Normalize + write the advisory artifact.
    out_path = phase_dir / "external-review.md"
    out_path.write_text(normalize_findings(result, model))

    findings = result.get("findings") or []
    gating = sum(
        1 for f in findings if str(f.get("severity", "")).lower() in ("blocker", "must-fix")
    )
    _status(
        f"ran ({len(findings)} findings, {gating} blocker/must-fix) → {out_path.name}"
    )
    return 0


if __name__ == "__main__":
    # Belt-and-suspenders: even an unexpected exception must not fail the phase.
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 — fail-open is the whole contract
        _status(f"skipped: unexpected error ({exc})")
        sys.exit(0)
