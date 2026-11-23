"""``clinic-rag ui build``: install UI dependencies and compile the SPA (T16)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import typer


def ui_source_dir() -> Path:
    """Return the ``ui/`` source directory of a source checkout."""
    return Path(__file__).resolve().parents[5] / "ui"


def register(app: typer.Typer) -> None:
    """Register the ``ui`` command group on the root app."""
    ui_app = typer.Typer(help="Build the React web UI served by `clinic-rag serve`.")
    app.add_typer(ui_app, name="ui")

    @ui_app.command("build")
    def build() -> None:
        """Install UI dependencies and build the SPA into the Python package."""
        source = ui_source_dir()
        if not (source / "package.json").is_file():
            typer.echo(
                f"UI sources not found at {source}; installers ship a prebuilt UI.", err=True
            )
            raise typer.Exit(code=3)
        pnpm = shutil.which("pnpm")
        if pnpm is None:
            typer.echo(
                "pnpm is required to build the UI. Install it with "
                '`npm install --global --prefix "$HOME/.local" pnpm@12.21.0`.',
                err=True,
            )
            raise typer.Exit(code=3)
        commands = (
            [pnpm, "--dir", str(source), "install", "--frozen-lockfile"],
            [pnpm, "--dir", str(source), "build"],
        )
        for command in commands:
            result = subprocess.run(command, check=False)  # noqa: S603 - fixed pnpm argv
            if result.returncode != 0:
                typer.echo(f"UI build failed: {' '.join(command)}", err=True)
                raise typer.Exit(code=3)


__all__ = ["register", "ui_source_dir"]
