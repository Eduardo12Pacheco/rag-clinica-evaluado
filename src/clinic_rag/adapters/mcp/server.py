"""MCP server with three read-only clinic knowledge tools (S45, T14).

One ``MCPServer`` instance is built per role: the retrieval role is bound to the
server instance (S18), so no tool argument can widen access. Tools are async
because the MCP SDK calls them from an event loop; each one delegates the
blocking search/answer work to a worker thread through ``anyio.to_thread``.
"""

from __future__ import annotations

from typing import Literal

import anyio
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from clinic_rag import __version__
from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.models import AnswerStatus, Role

MAX_QUESTION_CHARS = 1_000
MAX_K = 20
MIN_K = 1

_READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


class _Result(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SearchItem(_Result):
    """One retrieved chunk, rounded for a model-facing tool result."""

    chunk_id: str
    doc_id: str
    title: str
    heading_path: list[str] = Field(default_factory=list)
    text: str
    score: float
    classification: str


class SearchToolResult(_Result):
    """Ranked chunks the bound role is allowed to read."""

    items: list[SearchItem] = Field(default_factory=list)


class CitationItem(_Result):
    """One inline citation bound to a retrieved chunk."""

    n: int
    chunk_id: str
    doc_id: str
    title: str
    heading_path: list[str] = Field(default_factory=list)
    quote: str


class AnswerToolResult(_Result):
    """The agentic answer, its citations and the run trace id."""

    status: str
    answer: str
    abstained: bool
    partial: bool
    citations: list[CitationItem] = Field(default_factory=list)
    trace_id: str


class DocumentItem(_Result):
    """One role-filtered document summary."""

    id: str
    title: str
    classification: str
    status: str
    source_type: str
    version: int
    n_chunks: int
    updated_at: str
    versions: list[int] | None = None


class DocumentsToolResult(_Result):
    """Documents visible to the bound role."""

    items: list[DocumentItem] = Field(default_factory=list)


def _validate_text(value: str, *, field: str) -> str:
    text = value.strip()
    if not text:
        raise ToolError(f"{field} must not be empty")
    if len(value) > MAX_QUESTION_CHARS:
        raise ToolError(f"{field} must be at most {MAX_QUESTION_CHARS} characters")
    return text


def build_mcp_server(rag: ClinicRag, *, role: Role) -> MCPServer:
    """Build one role-bound MCP server exposing the read-only tool catalog."""
    server = MCPServer(
        name="clinica-ceibo-knowledge",
        title="Clínica Dental Ceibo — Conocimiento",
        description=(
            "Asistente de conocimiento de la Clínica Dental Ceibo con recuperación "
            "híbrida y control de acceso por rol."
        ),
        instructions=(
            "Servidor de solo lectura del asistente de conocimiento de la Clínica Dental "
            f"Ceibo (rol fijo: {role.value}). Use search_clinic_knowledge para recuperar "
            "fragmentos, answer_clinic_question para obtener una respuesta citada y "
            "list_documents para ver los documentos disponibles. No hay herramientas de "
            "escritura ni forma de elevar el rol desde una llamada."
        ),
        version=__version__,
    )

    @server.tool(
        name="search_clinic_knowledge",
        title="Buscar en la base de conocimiento",
        description=(
            "Recupera fragmentos de la base de conocimiento de la clínica que el rol "
            "puede leer. k se limita al rango 1-20."
        ),
        annotations=_READ_ONLY,
    )
    async def search_clinic_knowledge(
        query: str,
        k: int = 5,
        mode: Literal["hybrid", "bm25", "vector"] = "hybrid",
    ) -> SearchToolResult:
        text = _validate_text(query, field="query")
        limit = max(MIN_K, min(MAX_K, k))
        chunks = await anyio.to_thread.run_sync(
            lambda: rag.search(text, role=role, k=limit, mode=mode)
        )
        return SearchToolResult(
            items=[
                SearchItem(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    title=chunk.doc_title,
                    heading_path=list(chunk.heading_path),
                    text=chunk.text,
                    score=chunk.scores.rrf,
                    classification=chunk.classification.value,
                )
                for chunk in chunks
            ]
        )

    @server.tool(
        name="answer_clinic_question",
        title="Responder una pregunta de la clínica",
        description=(
            "Ejecuta el pipeline RAG con guardas, recuperación y validación de citas. "
            "La respuesta siempre va en español (usted) y cita sus fuentes."
        ),
        annotations=_READ_ONLY,
    )
    async def answer_clinic_question(
        question: str,
        conversation_id: str | None = None,
    ) -> AnswerToolResult:
        text = _validate_text(question, field="question")
        answer = await anyio.to_thread.run_sync(
            lambda: rag.ask(text, role=role, conversation_id=conversation_id)
        )
        return AnswerToolResult(
            status=answer.status.value,
            answer=answer.text,
            abstained=answer.status is AnswerStatus.ABSTAINED,
            partial=answer.partial,
            citations=[
                CitationItem(
                    n=citation.n,
                    chunk_id=citation.chunk_id,
                    doc_id=citation.doc_id,
                    title=citation.doc_title,
                    heading_path=list(citation.heading_path),
                    quote=citation.quote,
                )
                for citation in answer.citations
            ],
            trace_id=answer.trace_id,
        )

    @server.tool(
        name="list_documents",
        title="Listar documentos",
        description=(
            "Lista los documentos visibles para el rol del servidor. "
            "include_versions añade la versión actual conocida de cada documento."
        ),
        annotations=_READ_ONLY,
    )
    async def list_documents(include_versions: bool = False) -> DocumentsToolResult:
        documents = await anyio.to_thread.run_sync(lambda: rag.list_documents(role))
        return DocumentsToolResult(
            items=[
                DocumentItem(
                    id=document.id,
                    title=document.title,
                    classification=document.classification.value,
                    status=document.status,
                    source_type=document.source_type,
                    version=document.version,
                    n_chunks=document.n_chunks,
                    updated_at=document.updated_at,
                    versions=[document.version] if include_versions else None,
                )
                for document in documents
            ]
        )

    return server


__all__ = [
    "AnswerToolResult",
    "CitationItem",
    "DocumentItem",
    "DocumentsToolResult",
    "SearchItem",
    "SearchToolResult",
    "build_mcp_server",
]
