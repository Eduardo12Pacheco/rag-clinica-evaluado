"""Structured logging configuration (D44, S58).

Logs always go to **stderr**: stdout belongs to command output (and to the MCP
stdio JSON-RPC stream). ``auto`` renders pretty lines on a TTY and JSON lines
everywhere else, so ``serve``/``mcp`` are machine-readable by default.
"""

from __future__ import annotations

import logging
import sys
from typing import TextIO

import structlog

from clinic_rag.config import Settings


def configure_logging(settings: Settings, *, stream: TextIO | None = None) -> None:
    """Configure structlog for one process; safe to call more than once."""
    target = stream or sys.stderr
    renderer: structlog.types.Processor
    log_format = settings.log_format
    if log_format == "auto":
        log_format = "pretty" if target.isatty() else "json"
    if log_format == "json":
        renderer = structlog.processors.JSONRenderer(ensure_ascii=False)
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=target.isatty())

    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(file=target),
        cache_logger_on_first_use=False,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a bound logger; logs are rendered by ``configure_logging``."""
    return structlog.get_logger(name)  # type: ignore[no-any-return]


__all__ = ["configure_logging", "get_logger"]
