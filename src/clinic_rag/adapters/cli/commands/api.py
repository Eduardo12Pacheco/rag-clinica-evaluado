"""``clinic-rag api openapi``: committed OpenAPI snapshot (S44, D24, T15)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Annotated

import typer

from clinic_rag.adapters.api.app import create_app
from clinic_rag.config import Settings

DEFAULT_SNAPSHOT = Path("tests/fixtures/openapi.json")
api_app = typer.Typer(help="Inspect or snapshot the REST API schema.")


def render_openapi(snapshot_settings: Settings | None = None) -> str:
    """Render the deterministic OpenAPI document for the current app factory."""
    del snapshot_settings
    with tempfile.TemporaryDirectory(prefix="clinic-rag-openapi-") as tmp:
        settings = Settings(home=Path(tmp), fake=True)
        app = create_app(settings)
        payload = app.openapi()
        try:
            return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        finally:
            services = getattr(app.state, "services", None)
            if services is not None:
                services.container.close()


@api_app.command("openapi")
def api_openapi(
    ctx: typer.Context,
    write: Annotated[bool, typer.Option("--write", help="Write the snapshot to --path.")] = False,
    check: Annotated[
        bool, typer.Option("--check", help="Fail when the committed snapshot drifts.")
    ] = False,
    path: Annotated[Path, typer.Option("--path", help="Snapshot path.")] = DEFAULT_SNAPSHOT,
) -> None:
    """Write or drift-check the OpenAPI snapshot."""
    del ctx
    if write and check:
        typer.echo("error: --write and --check are mutually exclusive", err=True)
        raise typer.Exit(2)
    if not write and not check:
        typer.echo("error: pass --write or --check", err=True)
        raise typer.Exit(2)
    rendered = render_openapi()
    if check:
        if not path.is_file() or path.read_text(encoding="utf-8") != rendered:
            typer.echo(
                f"error: {path} is out of date; run clinic-rag api openapi --write",
                err=True,
            )
            raise typer.Exit(4)
        typer.echo(f"{path} up to date")
        raise typer.Exit(0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(rendered, encoding="utf-8")
    typer.echo(f"wrote {path}")
    raise typer.Exit(0)


def register(root: typer.Typer) -> None:
    """Register the ``api`` command group on the root app."""
    root.add_typer(api_app, name="api")


__all__ = ["DEFAULT_SNAPSHOT", "register", "render_openapi"]
