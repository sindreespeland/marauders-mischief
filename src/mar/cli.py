"""mar — Marauder's Mischief CLI."""

from __future__ import annotations

import typer
from rich.console import Console

from mar import __version__

app = typer.Typer(
    name="mar",
    help="Marauder's Mischief — an AI-native dev harness. Solemnly swear you're up to no good.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"mar {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """Marauder's Mischief — an AI-native dev harness."""


@app.command()
def init(
    target: str = typer.Option(
        "claude",
        "--target",
        help="Harness adapter target (claude, codex, cursor — only claude is implemented).",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing framework files without prompting.",
    ),
) -> None:
    """Scaffold a new repo with the harness installed."""
    console.print("[yellow]mar init: not implemented yet[/yellow]")
    raise typer.Exit(code=1)


@app.command()
def update(
    check: bool = typer.Option(
        False,
        "--check",
        help="Show what would change without applying.",
    ),
) -> None:
    """Pull the latest framework version and apply updates."""
    console.print("[yellow]mar update: not implemented yet[/yellow]")
    raise typer.Exit(code=1)


@app.command()
def status() -> None:
    """Show installed framework version and local drift."""
    console.print("[yellow]mar status: not implemented yet[/yellow]")
    raise typer.Exit(code=1)


@app.command()
def doctor() -> None:
    """Verify harness install integrity."""
    console.print("[yellow]mar doctor: not implemented yet[/yellow]")
    raise typer.Exit(code=1)
