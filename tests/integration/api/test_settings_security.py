"""Settings, API keys, model status and security headers (T15 acceptance)."""

from __future__ import annotations

import os

from support.api_client import create_api_key, csrf_headers, login


def test_settings_report_each_key_source_and_update_writes_audit(client) -> None:
    csrf = login(client)
    before = client.get("/api/v1/settings").json()
    updated = client.put("/api/v1/settings", json={"k": 7}, headers=csrf_headers(csrf))
    audit = client.get("/api/v1/audit").json()

    assert before["sources"]["k"] in {"default", "env"}
    assert before["values"]["k"] == 5
    assert updated.status_code == 200
    assert updated.json()["values"]["k"] == 7
    assert updated.json()["sources"]["k"] == "db"
    assert any(item["event"] == "settings.changed" for item in audit["items"])


def test_settings_write_requires_admin_and_rejects_unknown_keys(client) -> None:
    csrf = login(client, "recepcion")
    forbidden = client.put("/api/v1/settings", json={"k": 3}, headers=csrf_headers(csrf))
    admin_csrf = login(client)
    invalid = client.put(
        "/api/v1/settings", json={"password_hash": "x"}, headers=csrf_headers(admin_csrf)
    )

    assert forbidden.status_code == 403
    assert invalid.status_code == 422


def test_openai_key_is_write_only_0600_and_never_echoed(client, api_app) -> None:
    csrf = login(client)
    secret = "sk" + "-test-" + "a" * 24
    saved = client.put(
        "/api/v1/settings/openai-key",
        json={"api_key": secret},
        headers=csrf_headers(csrf),
    )
    listed = client.get("/api/v1/settings")
    status = client.get("/api/v1/models/status")

    assert saved.status_code == 200
    assert saved.json() == {"configured": True, "source": "file"}
    assert secret not in listed.text
    assert secret not in status.text
    assert listed.json()["values"]["openai_key"] == {"configured": True, "source": "file"}
    key_path = api_app.state.services.data_dir / "secrets" / "openai_api_key"
    assert key_path.is_file()
    if os.name == "posix":
        assert key_path.stat().st_mode & 0o777 == 0o600


def test_models_status_lists_chat_embeddings_and_reranker(client) -> None:
    login(client)
    payload = client.get("/api/v1/models/status").json()

    assert payload["chat"]["provider"] == "fake"
    assert payload["chat"]["ok"] is True
    assert payload["embeddings"]["dim"] == 256
    assert payload["reranker"]["downloaded"] is False
    assert payload["reranker"]["variant"] in {"avx2", "arm64"}


def test_api_key_creation_is_admin_only_and_revoke_invalidates_it(client) -> None:
    csrf = login(client)
    key = create_api_key(client, csrf, "operator")
    listed = client.get("/api/v1/api-keys").json()
    key_id = listed["items"][0]["id"]
    revoked = client.delete(f"/api/v1/api-keys/{key_id}", headers=csrf_headers(csrf))
    client.cookies.clear()
    after = client.get("/api/v1/documents", headers={"Authorization": f"Bearer {key}"})

    assert revoked.status_code == 204
    assert after.status_code == 401


def test_security_headers_are_present_on_every_response(client) -> None:
    response = client.get("/api/v1/health")

    policy = response.headers["content-security-policy"]
    assert policy == (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    )
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_script_payload_in_a_chunk_is_returned_as_json_not_html(client) -> None:
    csrf = login(client)
    payload = (
        "---\nid: xss-fixture\ntitle: XSS fixture\nclassification: public\n---\n\n"
        "# XSS fixture\n\n## Contenido\n\n"
        "<script>alert(1)</script> texto seguro.\n"
    )
    upload = client.post(
        "/api/v1/documents",
        files={"file": ("xss-fixture.md", payload.encode(), "text/markdown")},
        headers=csrf_headers(csrf),
    )
    chunks = client.get("/api/v1/documents/xss-fixture/chunks")

    assert upload.status_code == 201
    assert chunks.headers["content-type"].startswith("application/json")
    assert any("<script>alert(1)</script>" in item["text"] for item in chunks.json()["items"])


def test_health_endpoint_is_reachable_without_a_session(client) -> None:
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/ready").status_code == 200


def test_mcp_snippets_render_the_same_config_as_the_cli(client) -> None:
    login(client, "recepcion")
    default = client.get("/api/v1/mcp/snippets")
    cursor = client.get("/api/v1/mcp/snippets?client=cursor&role=operator")
    http = client.get("/api/v1/mcp/snippets?client=vscode&transport=http&role=operator")
    unknown = client.get("/api/v1/mcp/snippets?client=unknown")
    unsupported = client.get("/api/v1/mcp/snippets?client=claude-desktop&transport=http")

    assert default.status_code == 200
    payload = default.json()
    assert payload["client"] == "claude-desktop"
    assert payload["role"] == "patient"
    assert "mcpServers" in payload["snippet"]
    assert cursor.status_code == 200
    assert "clinica-ceibo" in cursor.json()["snippet"]
    assert "operator" in cursor.json()["snippet"]
    assert http.status_code == 200
    assert "<CLINIC_API_KEY>" in http.json()["snippet"]
    assert unknown.status_code == 422
    assert unsupported.status_code == 422


def test_mcp_snippets_require_operator_access(client) -> None:
    anonymous = client.get("/api/v1/mcp/snippets")
    csrf = login(client)
    patient_key = create_api_key(client, csrf, "patient")
    client.cookies.clear()
    as_patient_key = client.get(
        "/api/v1/mcp/snippets", headers={"Authorization": f"Bearer {patient_key}"}
    )

    assert anonymous.status_code == 401
    assert as_patient_key.status_code == 403
