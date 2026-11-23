"""Role-bound API key management endpoints (D23, S18, T15)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import Response

from clinic_rag.adapters.api.deps import AdminDep, Services
from clinic_rag.adapters.api.schemas import ApiKeyCreateRequest

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


def _key_payload(record: Any) -> dict[str, Any]:
    return {
        "id": record.id,
        "name": record.name,
        "role": record.role,
        "prefix": record.prefix,
        "created_at": record.created_at,
        "last_used_at": record.last_used_at,
        "revoked_at": record.revoked_at,
    }


@router.get("")
def list_api_keys(services: Services, principal: AdminDep) -> dict[str, Any]:
    """List API keys without exposing raw tokens or digests."""
    del principal
    items = services.auth.list_api_keys()
    return {"items": [_key_payload(item) for item in items], "total": len(items)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_api_key(
    body: ApiKeyCreateRequest, services: Services, principal: AdminDep
) -> dict[str, Any]:
    """Create one API key; the raw key is returned exactly once."""
    created = services.auth.create_api_key(body.name, body.role)
    services.container.audit.append(
        "api",
        "apikey.created",
        created.record.id,
        {"name": created.record.name, "role": created.record.role, "actor": principal.name},
    )
    return {"key": created.key, "api_key": _key_payload(created.record)}


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(key_id: str, services: Services, principal: AdminDep) -> Response:
    """Revoke one API key."""
    revoked = services.auth.revoke_api_key(key_id)
    if not revoked:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Clave no encontrada."}},
        )
    services.container.audit.append("api", "apikey.revoked", key_id, {"actor": principal.name})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
