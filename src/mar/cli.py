"""mar — Marauder's Mischief CLI."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from mar import __version__
from mar.install import INSTALL_MODES, MODEL_PROFILES, init_repo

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
        help=(
            f"Harness target. One of {sorted(INSTALL_MODES)}. "
            "'both' dual-installs Claude Code + Cursor (shared spine, both front doors)."
        ),
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite scaffolded files (.brain/, CLAUDE.md) even when they exist.",
    ),
    project_name: str | None = typer.Option(
        None,
        "--project-name",
        help="Project name used in template substitution. Defaults to the current directory name.",
    ),
    models: str = typer.Option(
        "anthropic",
        "--models",
        help=(
            f"Model profile. One of {list(MODEL_PROFILES)}. 'best-of-breed' is "
            "Cursor-only: emits native .cursor/agents/ with per-agent frontier "
            "models (Fable 5 planning, GPT-5.6 Sol verification/build, Gemini "
            "big reads, Composer test runners)."
        ),
    ),
) -> None:
    """Scaffold the harness into the current directory."""
    cwd = Path.cwd()

    if target not in INSTALL_MODES:
        console.print(
            f"[red]Unknown target:[/red] {target!r}. Supported: {sorted(INSTALL_MODES)}"
        )
        raise typer.Exit(code=2)

    if models not in MODEL_PROFILES:
        console.print(
            f"[red]Unknown models profile:[/red] {models!r}. Supported: {list(MODEL_PROFILES)}"
        )
        raise typer.Exit(code=2)

    console.print(
        f"[bold]Marauder's Mischief[/bold] v{__version__} → installing into [cyan]{cwd}[/cyan] "
        f"(target: [yellow]{target}[/yellow], models: [yellow]{models}[/yellow])"
    )

    try:
        report = init_repo(
            target_dir=cwd,
            adapter_name=target,
            force=force,
            project_name=project_name,
            models=models,
        )
    except Exception as e:
        console.print(f"[red]init failed:[/red] {e}")
        raise typer.Exit(code=1) from e

    console.print()
    console.print("[green]✓[/green] Install complete.")
    console.print(f"  framework files: {report.framework_installed}")
    console.print(
        f"  scaffolded:      {report.scaffolded_created} created, "
        f"{report.scaffolded_skipped} skipped (already present)"
    )
    console.print(f"  merged:          {report.merged_files}")
    if report.pruned:
        console.print(
            f"  pruned:          {report.pruned} stale framework file(s) from a prior version"
        )

    if report.pruned_paths:
        console.print()
        console.print("[dim]Pruned stale framework files (removed in this version):[/dim]")
        for path in report.pruned_paths[:5]:
            console.print(f"  [dim]{path}[/dim]")
        if len(report.pruned_paths) > 5:
            console.print(f"  [dim]... and {len(report.pruned_paths) - 5} more[/dim]")

    if report.scaffolded_skipped:
        console.print()
        console.print(
            "[dim]Skipped scaffolded files (use --force to overwrite):[/dim]"
        )
        for path in report.skipped_paths[:5]:
            console.print(f"  [dim]{path}[/dim]")
        if len(report.skipped_paths) > 5:
            console.print(f"  [dim]... and {len(report.skipped_paths) - 5} more[/dim]")

    console.print()
    console.print("[bold]Next steps:[/bold]")
    console.print("  1. [yellow]cd ops/memory && uv sync[/yellow]  (set up the memory pipeline)")
    console.print(
        "  2. Fill in [yellow].brain/CONTEXT.md[/yellow] "
        "and [yellow].brain/STATE.md[/yellow]"
    )
    console.print("  3. Solemnly swear you're up to no good.")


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
