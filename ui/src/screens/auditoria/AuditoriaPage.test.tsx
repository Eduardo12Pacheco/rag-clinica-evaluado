import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { API_BASE } from "../../api/types";
import { t } from "../../i18n/es-EC";
import { MOCK_AUDIT_EVENTS } from "../../test/fixtures";
import { demoUser } from "../../test/handlers";
import { renderScreen } from "../../test/render";
import { server } from "../../test/setup";
import { AuditoriaPage } from "./AuditoriaPage";

function renderPage() {
  return renderScreen(<AuditoriaPage />, "/auditoria");
}

function auditResponse(overrides: Record<string, unknown> = {}) {
  return HttpResponse.json({
    items: MOCK_AUDIT_EVENTS,
    total: MOCK_AUDIT_EVENTS.length,
    chain: { ok: true, events: MOCK_AUDIT_EVENTS.length, first_bad_seq: null },
    ...overrides,
  });
}

describe("AuditoriaPage", () => {
  it("shows the intact chain and the audit rows", async () => {
    renderPage();
    expect(await screen.findByText(t("auditoria.chain.ok", { count: 3 }))).toBeInTheDocument();
    const table = await screen.findByTestId("audit-table");
    expect(within(table).getAllByRole("row").slice(1)).toHaveLength(3);
    expect(within(table).getByText("ingest.document")).toBeInTheDocument();
    expect(within(table).getByText(t("audit.event.ingest.document"))).toBeInTheDocument();
    expect(within(table).getByText(t("audit.actor.ingest"))).toBeInTheDocument();
    expect(within(table).getAllByTestId("short-id")).toHaveLength(3);
  });

  it("shows a broken chain at the reported sequence", async () => {
    server.use(
      http.get(`${API_BASE}/audit`, () =>
        auditResponse({ chain: { ok: false, events: 12, first_bad_seq: 12 } }),
      ),
    );
    renderPage();
    expect(
      await screen.findByText(t("auditoria.chain.broken", { seq: 12 })),
    ).toBeInTheDocument();
  });

  it("filters by actor through the API query", async () => {
    let requested = "";
    server.use(
      http.get(`${API_BASE}/audit`, ({ request }) => {
        requested = new URL(request.url).searchParams.get("actor") ?? "";
        return auditResponse();
      }),
    );
    renderPage();
    await screen.findByTestId("audit-table");
    await userEvent.type(screen.getByLabelText(t("auditoria.filters.actor")), "api");
    await waitFor(() => expect(requested).toBe("api"));
  });

  it("renders an empty table inside the frame", async () => {
    server.use(http.get(`${API_BASE}/audit`, () => auditResponse({ items: [], total: 0 })));
    renderPage();
    expect(await screen.findByTestId("table-empty")).toHaveTextContent(t("auditoria.empty"));
  });

  it("renders an error banner when the audit cannot load", async () => {
    server.use(
      http.get(`${API_BASE}/audit`, () =>
        HttpResponse.json({ error: { code: "boom", message: "Falló" } }, { status: 500 }),
      ),
    );
    renderPage();
    expect(await screen.findByText(t("auditoria.error"))).toBeInTheDocument();
  });

  it("lets an admin verify the chain", async () => {
    server.use(
      http.get(`${API_BASE}/auth/me`, () =>
        HttpResponse.json({ ...demoUser, name: "admin", role: "admin" }),
      ),
      http.get(`${API_BASE}/audit/verify`, () =>
        HttpResponse.json({ ok: true, events: 3, first_bad_seq: null }),
      ),
    );
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: t("auditoria.chain.verify") }));
    expect(await screen.findByTestId("toast")).toHaveTextContent(
      t("auditoria.chain.verified"),
    );
  });
});
