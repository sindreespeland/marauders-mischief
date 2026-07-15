"""Smoke tests for the mar CLI."""

from __future__ import annotations

from typer.testing import CliRunner

from mar import __version__
from mar.cli import app

runner = CliRunner()


def test_version_flag_prints_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_help_includes_branding() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Marauder" in result.stdout


def test_init_unknown_target_exits_nonzero() -> None:
    result = runner.invoke(app, ["init", "--target", "nonsense"])
    assert result.exit_code == 2
    assert "Unknown target" in result.stdout


def test_status_placeholder_exits_nonzero() -> None:
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 1


def test_doctor_placeholder_exits_nonzero() -> None:
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 1


def test_init_unknown_models_profile_exits_nonzero() -> None:
    result = runner.invoke(app, ["init", "--target", "both", "--models", "budget"])
    assert result.exit_code == 2
    assert "Unknown models profile" in result.output
