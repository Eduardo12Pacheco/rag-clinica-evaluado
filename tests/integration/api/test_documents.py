"""Document management, uploads, quarantine and chunk access (T15)."""

from __future__ import annotations

from pathlib import Path

from support.api_client import SAMPLE, create_api_key, csrf_headers, login


def _upload(client, csrf: str, path: Path, **data: str):
    return client.post(
        "/api/v1/documents",
        files={"file": (path.name, path.read_bytes(), "application/octet-stream")},
        data=data or None,
        headers=csrf_headers(csrf),
    )


def test_document_list_is_role_filtered(client) -> None:
    csrf = login(client)
    operator = client.get("/api/v1/documents")
    key = create_api_key(client, csrf, "patient")
    client.cookies.clear()
    patient = client.get("/api/v1/documents", headers={"Authorization": f"Bearer {key}"})

    assert operator.status_code == 200
    assert operator.json()["total"] == 16
    assert patient.json()["total"] == 15
    assert all(item["classification"] == "public" for item in patient.json()["items"])


def test_document_detail_versions_and_chunks_hide_internal_from_patient_key(client) -> None:
    csrf = login(client)
    detail = client.get("/api/v1/documents/horarios-y-sedes")
    versions = client.get("/api/v1/documents/horarios-y-sedes/versions")
    chunks = client.get("/api/v1/documents/horarios-y-sedes/chunks")
    internal = client.get("/api/v1/documents/protocolo-recepcion/chunks")
    internal_chunk_id = internal.json()["items"][0]["chunk_id"]

    assert detail.status_code == 200
    assert "08:00" in detail.json()["canonical_text"]
    assert versions.json()["total"] == 1
    assert chunks.json()["total"] >= 1
    assert internal.status_code == 200

    key = create_api_key(client, csrf, "patient")
    client.cookies.clear()
    headers = {"Authorization": f"Bearer {key}"}
    assert client.get("/api/v1/documents/protocolo-recepcion", headers=headers).status_code == 404
    assert client.get(f"/api/v1/chunks/{internal_chunk_id}", headers=headers).status_code == 404
    public_chunk = client.get(
        f"/api/v1/chunks/{chunks.json()['items'][0]['chunk_id']}", headers=headers
    )
    assert public_chunk.status_code == 200


def test_upload_pdf_and_markdown_as_admin_and_forbid_recepcion(client) -> None:
    csrf = login(client)
    pdf = _upload(
        client, csrf, SAMPLE / "formats" / "lista-de-precios.pdf", classification="public"
    )
    again = _upload(
        client, csrf, SAMPLE / "formats" / "lista-de-precios.pdf", classification="public"
    )
    rec_csrf = login(client, "recepcion")
    forbidden = _upload(
        client, rec_csrf, SAMPLE / "formats" / "lista-de-precios.pdf", classification="public"
    )

    assert pdf.status_code == 201, pdf.text
    assert pdf.json()["action"] == "added"
    assert again.status_code == 201
    assert again.json()["action"] == "unchanged"
    assert forbidden.status_code == 403


def test_poisoned_upload_is_quarantined_and_can_be_released(client) -> None:
    csrf = login(client)
    path = SAMPLE / "adversarial" / "promociones-poisoned.md"
    quarantined = _upload(client, csrf, path)
    released = client.post(
        "/api/v1/documents/promociones-poisoned/release", headers=csrf_headers(csrf)
    )
    listed = client.get("/api/v1/documents/promociones-poisoned")

    assert quarantined.status_code == 201
    assert quarantined.json()["action"] == "quarantined"
    assert released.status_code == 200
    assert released.json()["action"] in {"added", "updated"}
    assert listed.json()["status"] == "active"


def test_delete_removes_chunks_but_keeps_versions(client) -> None:
    csrf = login(client)
    deleted = client.delete("/api/v1/documents/horarios-y-sedes", headers=csrf_headers(csrf))
    after = client.get("/api/v1/documents/horarios-y-sedes")
    versions = client.get("/api/v1/documents/horarios-y-sedes/versions")

    assert deleted.status_code == 204
    assert after.json()["status"] == "deleted"
    assert versions.json()["total"] == 1
    assert client.get("/api/v1/documents/horarios-y-sedes/chunks").json()["total"] == 0


def test_upload_over_20_megabytes_returns_413(client) -> None:
    csrf = login(client)
    payload = b"a" * (20 * 1024 * 1024 + 1)
    response = client.post(
        "/api/v1/documents",
        files={"file": ("too-big.md", payload, "text/markdown")},
        headers=csrf_headers(csrf),
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


def test_reingest_uses_the_stored_canonical_text(client) -> None:
    csrf = login(client)
    response = client.post(
        "/api/v1/documents/horarios-y-sedes/reingest", headers=csrf_headers(csrf)
    )

    assert response.status_code == 200
    assert response.json()["action"] == "unchanged"
