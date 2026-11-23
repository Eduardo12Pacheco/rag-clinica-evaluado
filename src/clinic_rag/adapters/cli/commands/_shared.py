"""Shared types for command modules that receive the composition root from main."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

import typer

from clinic_rag.bootstrap import Container, build_container
from clinic_rag.config import Settings
from clinic_rag.domain.models import IngestReport

ContainerFactory = Callable[[typer.Context], AbstractContextManager[Container]]


def merge_reports(total: IngestReport, report: IngestReport) -> IngestReport:
    """Sum two ingestion reports (counts and warnings)."""
    return IngestReport(
        added=total.added + report.added,
        updated=total.updated + report.updated,
        unchanged=total.unchanged + report.unchanged,
        deleted=total.deleted + report.deleted,
        quarantined=total.quarantined + report.quarantined,
        failed=total.failed + report.failed,
        warnings=[*total.warnings, *report.warnings],
    )


def current_settings(ctx: typer.Context) -> Settings:
    """Return the settings stored by the root callback (or environment defaults)."""
    obj = ctx.ensure_object(dict)
    settings = obj.get("settings")
    if not isinstance(settings, Settings):
        settings = Settings()
        obj["settings"] = settings
    return settings


@contextmanager
def container_for(settings: Settings) -> Iterator[Container]:
    """Build, yield and close a container for one command invocation."""
    instance = build_container(settings)
    try:
        yield instance
    finally:
        instance.close()


__all__ = ["ContainerFactory", "container_for", "current_settings", "merge_reports"]
