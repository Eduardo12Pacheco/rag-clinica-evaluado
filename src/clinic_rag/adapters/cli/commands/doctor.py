"""``clinic-rag doctor``: environment diagnostics (S59, D32)."""

from __future__ import annotations

import importlib.resources
import json
import os
import socket
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Column, Table

import clinic_rag
from clinic_rag.adapters.cli.commands._shared import ContainerFactory, current_settings
from clinic_rag.adapters.rerank.model_store import HfModelStore
from clinic_rag.adapters.secrets import openai_key_status
from clinic_rag.application.ports import DocumentFilters
from clinic_rag.bootstrap import Container
from clinic_rag.config import Settings
from clinic_rag.domain.models import Role

console = Console(width=200)
OK = "ok"
WARN = "warning"
FAIL = "fail"


@dataclass(frozen=True)
class Check:
    """One diagnostics line."""

    name: str
    status: str
    detail: str


def _check_python() -> Check:
    version = ".".join(str(part) for part in sys.version_info[:3])
    status = OK if sys.version_info[:2] >= (3, 12) else FAIL
    return Check("python", status, f"{version}")


def _check_frozen() -> Check:
    """Report whether the process runs from a PyInstaller bundle (S62, T21)."""
    frozen = "true" if getattr(sys, "frozen", False) else "false"
    return Check("frozen", OK, frozen)


def _check_sqlite(instance: Container) -> list[Check]:
    checks: list[Check] = []
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("CREATE VIRTUAL TABLE probe USING fts5(x)")
        fts = "FTS5 ok"
        status = OK
    except sqlite3.OperationalError as exc:  # pragma: no cover - SQLite always ships FTS5
        fts = f"FTS5 unavailable: {exc}"
        status = FAIL
    finally:
        connection.close()
    loadable = hasattr(sqlite3.Connection, "enable_load_extension")
    checks.append(Check("sqlite", status, f"{sqlite3.sqlite_version} · {fts}"))
    if not loadable:  # pragma: no cover - platform dependent
        checks.append(
            Check("sqlite_extensions", WARN, "enable_load_extension missing; vector fallback")
        )
    checks.append(
        Check(
            "sqlite_vec",
            OK if instance.vector.backend == "sqlite-vec" else WARN,
            instance.vector.backend,
        )
    )
    return checks


def _check_data_dir(instance: Container) -> Check:
    probe = instance.settings.data_dir / ".doctor-probe"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return Check("data_dir", OK, str(instance.settings.data_dir))
    except OSError as exc:  # pragma: no cover - permission dependent
        return Check("data_dir", FAIL, f"not writable: {exc}")


def _check_ports(settings: Settings) -> Check:
    busy: list[int] = []
    for port in (settings.port, settings.mcp_port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                busy.append(port)
    if busy:
        return Check("ports", WARN, f"in use: {', '.join(str(port) for port in busy)}")
    return Check("ports", OK, f"{settings.port} and {settings.mcp_port} free")


def _check_ollama(settings: Settings, *, offline: bool) -> Check:
    provider = "fake" if settings.fake else settings.chat_provider
    if offline:
        return Check("ollama", OK, "skipped (offline)")
    if provider != "ollama" and settings.embedding_provider != "ollama":
        return Check("ollama", OK, "skipped (provider is not ollama)")
    try:
        import httpx  # noqa: PLC0415 - optional probe path
    except ImportError:  # pragma: no cover - httpx is a runtime dependency
        return Check("ollama", FAIL, "httpx is not installed")
    try:
        response = httpx.get(f"{settings.ollama_url}/api/tags", timeout=2.0)
        response.raise_for_status()
        names = [str(item["name"]) for item in response.json()["models"] if item.get("name")]
    except Exception as exc:
        return Check("ollama", FAIL, f"unreachable at {settings.ollama_url}: {type(exc).__name__}")
    required = [settings.chat_model]
    if settings.embedding_provider == "ollama":
        required.append(settings.embedding_model)
    missing = [
        model
        for model in required
        if not any(name == model or name.startswith(f"{model}:") for name in names)
    ]
    if missing:
        return Check("ollama", FAIL, f"missing models: {', '.join(missing)}")
    return Check("ollama", OK, f"reachable · {len(names)} models")


def _check_openai(settings: Settings) -> Check:
    providers = {settings.chat_provider, settings.embedding_provider}
    if "openai" not in providers or settings.fake:
        return Check("openai_key", OK, "not required")
    status = openai_key_status(settings.data_dir)
    if status.configured:
        return Check("openai_key", OK, f"configured ({status.source})")
    return Check("openai_key", FAIL, "OPENAI_API_KEY is not set")


def _check_reranker(settings: Settings) -> Check:
    if settings.rerank_provider == "none" or settings.fake:
        return Check("reranker", OK, "disabled")
    if settings.rerank_provider == "fake":
        return Check("reranker", OK, "fake lexical reranker")
    status = HfModelStore(settings.data_dir, variant=settings.rerank_onnx_variant).status()
    if status.downloaded:
        return Check("reranker", OK, f"onnx {status.variant} · {status.bytes} bytes")
    return Check("reranker", WARN, "onnx model not downloaded (optional)")


def _check_ui(settings: Settings) -> Check:
    index = settings.ui_dir or Path(clinic_rag.__file__).parent / "web" / "static" / "index.html"
    if index.is_file():
        return Check("ui", OK, str(index))
    return Check("ui", WARN, "UI not built (run clinic-rag ui build)")


def _check_migrations(instance: Container) -> Check:
    from alembic.config import Config  # noqa: PLC0415 - diagnostics path
    from alembic.runtime.migration import MigrationContext  # noqa: PLC0415
    from alembic.script import ScriptDirectory  # noqa: PLC0415

    migrations = Path(str(importlib.resources.files("clinic_rag.adapters.storage"))) / "migrations"
    config = Config()
    config.set_main_option("script_location", str(migrations))
    head = ScriptDirectory.from_config(config).get_current_head()
    with instance.engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    if current == head:
        return Check("migrations", OK, f"head {head}")
    return Check("migrations", FAIL, f"database at {current}, head is {head}")


def _check_embeddings(instance: Container) -> Check:
    profile = instance.embeddings.profile
    documents = instance.document_store.list_documents(DocumentFilters(role=Role.OPERATOR))
    if not documents:
        return Check("embeddings", WARN, "no documents indexed (run clinic-rag seed)")
    missing = len(instance.document_store.missing_embeddings(profile))
    if missing:
        return Check(
            "embeddings", FAIL, f"{missing} chunks without vectors (run clinic-rag index embed)"
        )
    return Check("embeddings", OK, profile.id)


def _check_langsmith() -> Check:
    enabled = os.environ.get("LANGCHAIN_TRACING_V2") or os.environ.get("LANGSMITH_TRACING")
    if enabled and enabled.lower() not in {"0", "false", "off", ""}:
        return Check("langsmith", WARN, "external tracing enabled through LangChain env vars")
    return Check("langsmith", OK, "disabled")


def collect_checks(instance: Container, *, offline: bool) -> list[Check]:
    """Run every doctor check and return the results in display order."""
    settings = instance.settings
    checks = [_check_python(), _check_frozen(), *_check_sqlite(instance), _check_data_dir(instance)]
    checks.extend(
        [
            _check_ports(settings),
            _check_ollama(settings, offline=offline),
            _check_openai(settings),
            _check_reranker(settings),
            _check_ui(settings),
            _check_migrations(instance),
            _check_embeddings(instance),
            _check_langsmith(),
        ]
    )
    return checks


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``doctor`` command on the root app (it never raises)."""

    @app.command("doctor")
    def doctor(
        ctx: typer.Context,
        offline: Annotated[
            bool, typer.Option("--offline", help="Skip Ollama and other network checks.")
        ] = False,
        json_output: Annotated[
            bool, typer.Option("--json", help="Print a single JSON document.")
        ] = False,
    ) -> None:
        """Check Python, SQLite, indexes, models, ports, migrations and embeddings."""
        current_settings(ctx)
        try:
            with container(ctx) as instance:
                checks = collect_checks(instance, offline=offline)
        except Exception as exc:
            checks = [Check("startup", FAIL, f"{type(exc).__name__}: {exc}")]
        failed = [check for check in checks if check.status == FAIL]
        payload = {
            "ok": not failed,
            "checks": [
                {"name": check.name, "status": check.status, "detail": check.detail}
                for check in checks
            ],
        }
        if json_output:
            typer.echo(json.dumps(payload, ensure_ascii=False))
        else:
            table = Table(
                Column("Check", no_wrap=True),
                Column("Status", no_wrap=True),
                Column("Detail"),
            )
            styles = {OK: "green", WARN: "yellow", FAIL: "red"}
            for check in checks:
                table.add_row(
                    check.name,
                    f"[{styles[check.status]}]{check.status}[/{styles[check.status]}]",
                    check.detail,
                )
            console.print(table, crop=False)
            typer.echo("doctor: " + ("ok" if not failed else f"{len(failed)} failed"))
        raise typer.Exit(0 if not failed else 1)


__all__ = ["Check", "collect_checks", "register"]
