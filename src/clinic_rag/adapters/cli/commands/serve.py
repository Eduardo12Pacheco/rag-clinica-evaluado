"""``clinic-rag serve``: API, SSE, MCP mounts and the built SPA on one port (T15)."""

from __future__ import annotations

import threading
import webbrowser
from pathlib import Path
from typing import Annotated

import typer
import uvicorn

from clinic_rag.adapters.api.app import create_app
from clinic_rag.adapters.cli.commands._shared import current_settings
from clinic_rag.config import Settings


def register(app: typer.Typer) -> None:
    """Register the ``serve`` command on the root app."""

    @app.command("serve")
    def serve(
        ctx: typer.Context,
        host: Annotated[str | None, typer.Option("--host", help="Bind host.")] = None,
        port: Annotated[int | None, typer.Option("--port", help="Bind port.")] = None,
        open_browser: Annotated[
            bool, typer.Option("--open", help="Open the web UI in the default browser.")
        ] = False,
        no_ui: Annotated[
            bool,
            typer.Option("--no-ui", help="Do not serve the compiled web UI."),
        ] = False,
    ) -> None:
        """Serve the REST API, MCP endpoints and web UI (127.0.0.1 by default)."""
        settings = current_settings(ctx)
        overrides: dict[str, object] = {}
        if host is not None:
            overrides["host"] = host
        if port is not None:
            overrides["port"] = port
        if no_ui:
            overrides["ui_dir"] = settings.data_dir / "no-ui"
        effective = settings.model_copy(update=overrides)
        application = create_app(effective)
        target_host = effective.host
        target_port = effective.port
        if open_browser:
            url = f"http://{target_host}:{target_port}/"
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()
        uvicorn.run(
            application,
            host=target_host,
            port=target_port,
            log_config=None,
        )


def _ui_path(settings: Settings) -> Path | None:
    return settings.ui_dir


__all__ = ["register"]
