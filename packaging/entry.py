"""PyInstaller entry point for the ``clinic-rag`` desktop bundle (S62, D37)."""

from __future__ import annotations

import multiprocessing

from clinic_rag.adapters.cli.main import app


def main() -> None:
    """Prepare frozen multiprocessing support and run the Typer application."""
    multiprocessing.freeze_support()
    app()


if __name__ == "__main__":
    main()
