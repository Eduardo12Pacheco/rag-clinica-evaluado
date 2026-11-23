"""Audit chain, traces and export endpoints (T15 acceptance)."""

from __future__ import annotations

from sqlalchemy import text

from support.api_client import SAMPLE, csrf_headers, login


def test_audit_lists_login_ingest_and_delete_events(client, api_app) -> None:
    csrf = login(client)
    uploaded = client.post(
        "/api/v1/documents",
        files={
            "file": (
                "informacion-sedes.html",
                (SAMPLE / "formats" / "informacion-sedes.html").read_bytes(),
                "text/html",
            )
        },
        data={"classification": "public"},
        headers=csrf_headers(csrf),
    )
    assert uploaded.status_code == 201, uploaded.text
    client.delete("/api/v1/documents/informacion-sedes", headers=csrf_headers(csrf))
    payload = client.get("/api/v1/audit").json()

    events = {item["event"] for item in payload["items"]}
    assert {"auth.login", "ingest.document", "doc.delete"} <= events
    assert payload["chain"]["ok"] is True
    assert payload["chain"]["events"] > 0
    assert payload["chain"]["first_bad_seq"] is None
    verify = client.get("/api/v1/audit/verify")
    assert verify.status_code == 200
    assert verify.json()["ok"] is True


def test_tampered_audit_row_reports_its_sequence(client, api_app) -> None:
    login(client)
    engine = api_app.state.services.container.engine
    with engine.begin() as conn:
        seq = conn.execute(text("SELECT MAX(seq) FROM audit_events")).scalar_one()
        conn.execute(text("DROP TRIGGER audit_no_update"))
        conn.execute(
            text("UPDATE audit_events SET data = '{\"tampered\": true}' WHERE seq = :seq"),
            {"seq": seq},
        )

    verify = client.get("/api/v1/audit/verify")

    assert verify.status_code == 200
    assert verify.json()["ok"] is False
    assert verify.json()["first_bad_seq"] == seq


def test_csv_export_requires_admin_and_has_a_header(client) -> None:
    admin_csrf = login(client)
    admin = client.get("/api/v1/audit/export.csv", headers=csrf_headers(admin_csrf))
    recepcion_csrf = login(client, "recepcion")
    forbidden = client.get("/api/v1/audit/export.csv", headers=csrf_headers(recepcion_csrf))

    assert admin.status_code == 200
    assert admin.headers["content-type"].startswith("text/csv")
    assert admin.text.splitlines()[0] == "seq,ts,actor,event,subject,hash"
    assert forbidden.status_code == 403


def test_trace_list_and_detail_are_redacted(client) -> None:
    csrf = login(client)
    client.post(
        "/api/v1/query",
        json={"question": "¿Cuánto cuesta la limpieza dental?"},
        headers=csrf_headers(csrf),
    )
    listing = client.get("/api/v1/traces").json()

    assert listing["total"] >= 1
    trace_id = listing["items"][0]["id"]
    detail = client.get(f"/api/v1/traces/{trace_id}")
    assert detail.status_code == 200
    assert detail.json()["data"]["nodes"]
    assert detail.json()["question_redacted"]
    assert client.get("/api/v1/traces/does-not-exist").status_code == 404
