"""``clinic-rag config docs``: generated configuration reference (S57, T11)."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Annotated, Any

import typer
from pydantic.fields import FieldInfo

from clinic_rag.adapters.cli.commands._shared import ContainerFactory
from clinic_rag.config import Settings

DEFAULT_DOCS_PATH = Path("docs/CONFIGURATION.md")
DB_OVERRIDABLE = frozenset(
    {
        "chat_provider",
        "chat_model",
        "embedding_provider",
        "embedding_model",
        "judge",
        "rerank_provider",
        "chunker",
        "analyzer",
        "retrieval_mode",
        "k",
        "fetch_k",
        "rrf_k",
        "context_k",
    }
)


def _type_name(annotation: Any) -> str:
    text = inspect.formatannotation(annotation)
    # Python 3.13 moved pathlib.Path into pathlib._local; render it as before.
    text = text.replace("pathlib._local.", "pathlib.")
    return text.replace("pathlib.", "").replace("typing.", "").replace("|", "\\|")


def _default_name(field: FieldInfo) -> str:
    default = field.get_default(call_default_factory=True)
    if default is None:
        return "—"
    if isinstance(default, Path):
        return str(default)
    if isinstance(default, str):
        return f"`{default}`"
    return json.dumps(default) if not isinstance(default, str) else default


def render_configuration_docs() -> str:
    """Render the Spanish configuration reference from the settings model."""
    lines = [
        "# Configuración",
        "",
        "Documento generado por `clinic-rag config docs --write docs/CONFIGURATION.md`.",
        "No lo edite a mano: el test de deriva falla si el modelo y el documento difieren.",
        "",
        "Todas las variables usan el prefijo `CLINIC_` y se leen del entorno. Nunca se lee",
        "un archivo `.env`. La precedencia es **entorno > override guardado en la base de",
        "datos (solo las claves marcadas) > valor por defecto**.",
        "",
        "| Variable | Tipo | Por defecto | Descripción | Precedencia |",
        "|---|---|---|---|---|",
    ]
    for name, field in Settings.model_fields.items():
        variable = f"CLINIC_{name.upper()}"
        description = (field.description or "").replace("|", "\\|")
        precedence = (
            "entorno > base de datos > defecto" if name in DB_OVERRIDABLE else "entorno > defecto"
        )
        lines.append(
            f"| `{variable}` | `{_type_name(field.annotation)}` | {_default_name(field)} | "
            f"{description} | {precedence} |"
        )
    lines.extend(
        [
            "",
            "## Notas",
            "",
            "- `CLINIC_FAKE=true` fuerza modelos fake deterministas (chat, embeddings, juez y",
            "  reranker); es el perfil usado por CI y por la demo sin GPU.",
            "- `CLINIC_HOME` define el directorio de datos (base SQLite, checkpoints, modelos",
            "  descargados, trazas y reportes).",
            "- Las claves de OpenAI nunca se documentan aquí: se leen de `OPENAI_API_KEY` o de",
            "  `CLINIC_HOME/secrets/openai_api_key` (permisos 0600) y la API solo reporta",
            "  `{configured, source}`.",
            "",
        ]
    )
    return "\n".join(lines)


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``config`` command group on the root app."""
    del container
    config_app = typer.Typer(help="Configuration reference generation.")
    app.add_typer(config_app, name="config")

    @config_app.command("docs")
    def config_docs(
        write: Annotated[
            Path | None,
            typer.Option("--write", help="Write the generated reference to this path."),
        ] = None,
        check: Annotated[
            bool,
            typer.Option("--check", help="Fail when the committed reference is stale."),
        ] = False,
    ) -> None:
        """Print, write or verify the generated configuration reference."""
        rendered = render_configuration_docs()
        if write is not None:
            write.parent.mkdir(parents=True, exist_ok=True)
            write.write_text(rendered, encoding="utf-8")
            typer.echo(f"wrote {write}")
        if check:
            current = (
                DEFAULT_DOCS_PATH.read_text(encoding="utf-8") if DEFAULT_DOCS_PATH.exists() else ""
            )
            if current != rendered:
                typer.echo(
                    f"error: {DEFAULT_DOCS_PATH} is out of date; run "
                    "clinic-rag config docs --write docs/CONFIGURATION.md",
                    err=True,
                )
                raise typer.Exit(4)
            typer.echo(f"{DEFAULT_DOCS_PATH}: up to date")
        if write is None and not check:
            typer.echo(rendered)


__all__ = ["register", "render_configuration_docs"]
