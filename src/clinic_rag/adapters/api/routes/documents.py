"""Document management, upload and chunk endpoints (S44, S49, T15)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response

from clinic_rag.adapters.api.auth import Principal
from clinic_rag.adapters.api.deps import AdminDep, OperatorDep, PrincipalDep, Services
from clinic_rag.application.ports import DocumentFilters
from clinic_rag.domain.errors import ClinicRagError, FileTooLarge
from clinic_rag.domain.models import Classification, Role

router = APIRouter(tags=["documents"])
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
UPLOAD_CHUNK = 1024 * 1024


def _document_payload(summary: Any) -> dict[str, Any]:
    return {
        "id": summary.id,
        "title": summary.title,
        "classification": summary.classification.value,
        "status": summary.status,
        "source_type": summary.source_type,
        "version": summary.version,
        "n_chunks": summary.n_chunks,
        "content_hash": summary.content_hash,
        "updated_at": summary.updated_at,
    }


def _chunk_payload(chunk: Any) -> dict[str, Any]:
    return {
        "chunk_id": chunk.chunk_id,
        "doc_id": chunk.document_id,
        "ordinal": chunk.ordinal,
        "version": chunk.version,
        "heading_path": list(chunk.heading_path),
        "text": chunk.text,
        "start": chunk.start,
        "end": chunk.end,
        "page": chunk.page,
        "classification": chunk.classification.value,
        "risk_flags": list(chunk.risk_flags),
        "token_estimate": chunk.token_estimate,
    }


def _visible(classification: Classification, principal: Principal) -> bool:
    return classification == Classification.PUBLIC or Role.OPERATOR in principal.retrieval_roles


@router.get("/documents")
def list_documents(  # noqa: PLR0913, PLR0917 - query filters
    services: Services,
    principal: PrincipalDep,
    q: str | None = Query(default=None, max_length=200),
    classification: str | None = Query(default=None),
    doc_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """List documents visible to the credential's clearance."""
    role = Role.OPERATOR if principal.is_operator else Role.PATIENT
    parsed_classification = Classification(classification) if classification else None
    filters = DocumentFilters(
        role=role,
        query=q,
        classification=parsed_classification,
        status=doc_status,
        limit=limit,
        offset=offset,
    )
    items = services.container.document_store.list_documents(filters)
    total = services.container.document_store.count_documents(filters)
    return {"items": [_document_payload(item) for item in items], "total": total}


@router.get("/documents/{doc_id}")
def get_document(doc_id: str, services: Services, principal: PrincipalDep) -> dict[str, Any]:
    """Return one document plus its canonical text for operators."""
    record = services.container.document_store.get_document(doc_id)
    if record is None or not _visible(record.classification, principal):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Documento no encontrado."}},
        )
    version = services.container.document_store.current_version(doc_id)
    payload: dict[str, Any] = {
        "id": record.id,
        "title": record.title,
        "classification": record.classification.value,
        "status": record.status,
        "source_type": record.source_type,
        "source_path": record.source_path,
        "version": record.current_version,
        "content_hash": record.content_hash,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
    }
    if principal.is_operator:
        payload["canonical_text"] = version.canonical_text if version is not None else ""
    return payload


@router.get("/documents/{doc_id}/versions")
def document_versions(doc_id: str, services: Services, principal: OperatorDep) -> dict[str, Any]:
    """Return the immutable version history of one document."""
    record = services.container.document_store.get_document(doc_id)
    if record is None or not _visible(record.classification, principal):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Documento no encontrado."}},
        )
    versions = services.container.document_store.list_versions(doc_id)
    return {
        "items": [
            {
                "version": item.version,
                "content_hash": item.content_hash,
                "title": item.title,
                "parser": item.parser,
                "text_length": item.text_length,
                "is_current": item.is_current,
                "created_at": item.created_at,
            }
            for item in versions
        ],
        "total": len(versions),
    }


@router.get("/documents/{doc_id}/chunks")
def document_chunks(
    doc_id: str,
    services: Services,
    principal: OperatorDep,
    version: int | None = Query(default=None, ge=1),
) -> dict[str, Any]:
    """Return the chunks of one document version."""
    record = services.container.document_store.get_document(doc_id)
    if record is None or not _visible(record.classification, principal):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Documento no encontrado."}},
        )
    chunks = services.container.document_store.list_chunks(doc_id, version=version)
    return {"items": [_chunk_payload(chunk) for chunk in chunks], "total": len(chunks)}


@router.get("/chunks/{chunk_id}")
def get_chunk(chunk_id: str, services: Services, principal: PrincipalDep) -> dict[str, Any]:
    """Return one chunk when the caller may read its classification."""
    chunk = services.container.document_store.get_chunk(chunk_id)
    if chunk is None or not _visible(chunk.classification, principal):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Fragmento no encontrado."}},
        )
    return _chunk_payload(chunk)


async def _read_upload(file: UploadFile) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        piece = await file.read(UPLOAD_CHUNK)
        if not piece:
            break
        total += len(piece)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail={
                    "error": {
                        "code": "file_too_large",
                        "message": "El archivo supera el límite de 20 MB.",
                    }
                },
            )
        chunks.append(piece)
    return b"".join(chunks)


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(  # noqa: PLR0913, PLR0917 - multipart form fields
    services: Services,
    principal: AdminDep,
    file: Annotated[UploadFile, File()],
    classification: Annotated[str | None, Form()] = None,
    doc_id: Annotated[str | None, Form()] = None,
    title: Annotated[str | None, Form()] = None,
    allow_flagged: Annotated[bool, Form()] = False,
) -> dict[str, Any]:
    """Ingest one uploaded file (Markdown, PDF, HTML or DOCX)."""
    del principal
    data = await _read_upload(file)
    try:
        outcome = services.container.ingest.ingest_bytes(
            data,
            file.filename or "upload.md",
            classification=classification,
            doc_id=doc_id,
            title=title,
            allow_flagged=allow_flagged,
        )
    except FileTooLarge as exc:
        raise HTTPException(
            status_code=413,
            detail={"error": {"code": "file_too_large", "message": str(exc)}},
        ) from exc
    except ClinicRagError as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": {"code": "ingest_failed", "message": str(exc)}},
        ) from exc
    return outcome.model_dump(mode="json")


@router.post("/documents/{doc_id}/reingest")
def reingest_document(doc_id: str, services: Services, principal: AdminDep) -> dict[str, Any]:
    """Re-run ingestion for the stored canonical text of a document."""
    del principal
    record = services.container.document_store.get_document(doc_id)
    version = services.container.document_store.current_version(doc_id)
    if record is None or version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Documento no encontrado."}},
        )
    try:
        outcome = services.container.ingest.ingest_bytes(
            version.canonical_text.encode("utf-8"),
            f"{doc_id}.md",
            classification=record.classification,
            doc_id=record.id,
            title=record.title,
        )
    except ClinicRagError as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": {"code": "ingest_failed", "message": str(exc)}},
        ) from exc
    return outcome.model_dump(mode="json")


@router.post("/documents/{doc_id}/release")
def release_document(doc_id: str, services: Services, principal: AdminDep) -> dict[str, Any]:
    """Release a quarantined document into the active patient-facing index."""
    del principal
    try:
        outcome = services.container.ingest.release(doc_id)
    except ClinicRagError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": str(exc)}},
        ) from exc
    return outcome.model_dump(mode="json")


@router.post("/documents/scan", status_code=status.HTTP_202_ACCEPTED)
def scan_documents(
    body: dict[str, list[str]] | None, services: Services, principal: AdminDep
) -> dict[str, Any]:
    """Start a background ingestion job for explicit paths."""
    del principal
    paths = (body or {}).get("paths", [])

    def run(job: Any) -> dict[str, Any]:
        job.emit("progress", {"done": 0, "total": len(paths), "label": "ingestando"})
        results: list[dict[str, Any]] = []
        for index, path in enumerate(paths, start=1):
            report = services.container.ingest.ingest_path(path)
            results.append(report.model_dump(mode="json"))
            job.emit("progress", {"done": index, "total": len(paths), "label": path})
        return {"reports": results}

    job = services.jobs.submit("documents.scan", run)
    return {"job_id": job.id}


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: str, services: Services, principal: AdminDep) -> Response:
    """Delete a document's chunks and derived indexes, keeping its history."""
    del principal
    deleted = services.container.ingest.delete(doc_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Documento no encontrado."}},
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["MAX_UPLOAD_BYTES", "router"]
