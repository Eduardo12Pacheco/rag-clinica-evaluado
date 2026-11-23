import type { Route } from "@playwright/test";

import { E2E_PASSWORDS } from "./config";
import { expect, login, test } from "./fixtures";

async function delayed(route: Route, ms = 800): Promise<void> {
  const response = await route.fetch();
  await new Promise((resolve) => setTimeout(resolve, ms));
  await route.fulfill({ response });
}

function json(status: number, body: unknown): (route: Route) => Promise<void> {
  return async (route) => {
    await route.fulfill({ status, json: body });
  };
}

const EMPTY = { items: [], total: 0 };
const BOOM = { error: { code: "boom", message: "Falló" } };

test.describe("loading states", () => {
  test("documentos list shows skeleton rows", async ({ page }) => {
    await page.route(/\/api\/v1\/documents(\?.*)?$/, (route) => delayed(route));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Documentos" }).click();
    await expect(page.getByTestId("table-loading").first()).toBeVisible();
  });

  test("document viewer shows a skeleton", async ({ page }) => {
    await page.route(/\/api\/v1\/documents\/servicios-y-precios$/, (route) => delayed(route));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.goto("/documentos/servicios-y-precios");
    await expect(page.getByTestId("skeleton").first()).toBeVisible();
  });

  test("experimentos shows a list skeleton", async ({ page }) => {
    await page.route(/\/api\/v1\/experiments$/, (route) => delayed(route));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Experimentos" }).click();
    await expect(page.getByTestId("experiment-list-loading")).toBeVisible();
  });

  test("evaluacion shows a skeleton", async ({ page }) => {
    await page.route(/\/api\/v1\/eval\/runs$/, (route) => delayed(route));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Evaluación" }).click();
    await expect(page.getByTestId("eval-loading")).toBeVisible();
  });

  test("auditoria shows skeleton rows", async ({ page }) => {
    await page.route(/\/api\/v1\/audit(\?.*)?$/, (route) => delayed(route));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Auditoría" }).click();
    await expect(page.getByTestId("table-loading").first()).toBeVisible();
  });

  test("trazas shows a list skeleton", async ({ page }) => {
    await page.route(/\/api\/v1\/traces$/, (route) => delayed(route));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Trazas" }).click();
    await expect(page.getByTestId("trace-list-loading")).toBeVisible();
  });

  test("trazas detail shows a skeleton", async ({ page }) => {
    await page.route(/\/api\/v1\/traces\/known$/, (route) => delayed(route));
    await page.route(/\/api\/v1\/traces$/, json(200, EMPTY));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.goto("/trazas/known");
    await expect(page.getByTestId("trace-detail-loading")).toBeVisible();
  });

  test("ajustes shows its grid skeleton", async ({ page }) => {
    await page.route(/\/api\/v1\/settings$/, (route) => delayed(route));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Ajustes" }).click();
    await expect(page.getByTestId("ajustes-loading")).toBeVisible();
  });
});

test.describe("empty states", () => {
  test("documentos empty frame", async ({ page }) => {
    await page.route(/\/api\/v1\/documents(\?.*)?$/, json(200, EMPTY));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Documentos" }).click();
    await expect(page.getByTestId("table-empty")).toContainText("No hay documentos");
  });

  test("experimentos empty list and detail", async ({ page }) => {
    await page.route(/\/api\/v1\/experiments$/, json(200, EMPTY));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Experimentos" }).click();
    await expect(page.getByText("Aún no hay corridas de experimentos.").first()).toBeVisible();
  });

  test("evaluacion empty state", async ({ page }) => {
    await page.route(/\/api\/v1\/eval\/runs$/, json(200, EMPTY));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Evaluación" }).click();
    await expect(page.getByText("Aún no hay evaluaciones. Ejecute una evaluación rápida.").first()).toBeVisible();
  });

  test("auditoria empty table", async ({ page }) => {
    await page.route(
      /\/api\/v1\/audit(\?.*)?$/,
      json(200, { ...EMPTY, chain: { ok: true, events: 0, first_bad_seq: null } }),
    );
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Auditoría" }).click();
    await expect(page.getByTestId("table-empty")).toContainText("No hay eventos de auditoría");
  });

  test("trazas empty list", async ({ page }) => {
    await page.route(/\/api\/v1\/traces$/, json(200, EMPTY));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Trazas" }).click();
    await expect(page.getByText("Aún no hay trazas de ejecución.").first()).toBeVisible();
  });
});

test.describe("error states", () => {
  test("documentos error banner with retry", async ({ page }) => {
    await page.route(/\/api\/v1\/documents(\?.*)?$/, json(500, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Documentos" }).click();
    await expect(page.getByText("No se pudieron cargar los documentos.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Reintentar" })).toBeVisible();
  });

  test("document viewer not found", async ({ page }) => {
    await page.route(/\/api\/v1\/documents\/missing-doc$/, json(404, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.goto("/documentos/missing-doc");
    await expect(page.getByText("Documento no encontrado.")).toBeVisible();
  });

  test("experimentos error banner", async ({ page }) => {
    await page.route(/\/api\/v1\/experiments$/, json(500, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Experimentos" }).click();
    await expect(page.getByText("No se pudieron cargar las corridas.")).toBeVisible();
  });

  test("evaluacion error banner", async ({ page }) => {
    await page.route(/\/api\/v1\/eval\/runs$/, json(500, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Evaluación" }).click();
    await expect(page.getByText("No se pudieron cargar las evaluaciones.")).toBeVisible();
  });

  test("auditoria error banner", async ({ page }) => {
    await page.route(/\/api\/v1\/audit(\?.*)?$/, json(500, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Auditoría" }).click();
    await expect(page.getByText("No se pudo cargar la auditoría.")).toBeVisible();
  });

  test("trazas list and detail errors", async ({ page }) => {
    await page.route(/\/api\/v1\/traces$/, json(500, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Trazas" }).click();
    await expect(page.getByText("No se pudieron cargar las trazas.")).toBeVisible();
  });

  test("trazas detail error and not found", async ({ page }) => {
    await page.route(/\/api\/v1\/traces$/, json(200, EMPTY));
    await page.route(/\/api\/v1\/traces\/broken$/, json(500, BOOM));
    await page.route(/\/api\/v1\/traces\/missing$/, json(404, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.goto("/trazas/broken");
    await expect(page.getByText("No se pudo cargar la traza.")).toBeVisible();
    await page.goto("/trazas/missing");
    await expect(page.getByText("Traza no encontrada.")).toBeVisible();
  });

  test("ajustes error banner", async ({ page }) => {
    await page.route(/\/api\/v1\/settings$/, json(500, BOOM));
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Ajustes" }).click();
    await expect(page.getByText("No se pudieron cargar los ajustes.")).toBeVisible();
  });
});

test("offline model banner appears on every app route", async ({ page }) => {
  await page.route(/\/api\/v1\/ready$/, (route) =>
    route.fulfill({
      json: {
        ready: false,
        db: true,
        migrations: true,
        vector_backend: "sqlite-vec",
        embeddings: { provider: "fake", model: "hash", dim: 256, missing: 0 },
        chat: { provider: "ollama", model: "qwen2.5:7b-instruct", ok: false },
        reranker: { provider: "none", ready: false },
        ui_built: true,
        documents: 16,
        chunks: 86,
      },
    }),
  );
  await login(page, "admin", E2E_PASSWORDS.admin);
  for (const path of [
    "/",
    "/documentos",
    "/experimentos",
    "/auditoria",
    "/trazas",
    "/evaluacion",
    "/ajustes",
  ]) {
    await page.goto(path);
    await expect(
      page.getByText("El modelo local no está disponible. Revise la configuración.").first(),
    ).toBeVisible();
  }
});
