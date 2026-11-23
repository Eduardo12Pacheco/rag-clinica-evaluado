import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, test } from "@playwright/test";

import { E2E_PASSWORDS } from "./config";
import {
  expectNoHorizontalScroll,
  expectNoSeriousA11y,
  login,
  trackConsoleErrors,
} from "./helpers";

const REPO_ROOT = resolve(fileURLToPath(new URL(".", import.meta.url)), "..", "..");
const POISONED_FIXTURE = resolve(
  REPO_ROOT,
  "src/clinic_rag/sample_data/adversarial/promociones-poisoned.md",
);

async function openDocument(page: import("@playwright/test").Page, title: string): Promise<void> {
  const row = page.getByTestId("document-table").getByRole("row").filter({ hasText: title });
  await row.click();
  await expect(page.getByTestId("document-drawer")).toBeVisible();
}

test.describe("documentos", () => {
  test("lists 16 documents, opens the drawer and the viewer with highlighted chunks", async ({
    page,
  }) => {
    const errors = trackConsoleErrors(page);
    await login(page, "recepcion", E2E_PASSWORDS.recepcion);
    await page.getByRole("link", { name: "Documentos" }).click();

    const table = page.getByTestId("document-table");
    await expect(table.locator("tbody tr")).toHaveCount(16);
    await expect(table.getByText("Interno", { exact: true })).toHaveCount(1);
    await expectNoHorizontalScroll(page);

    await page.setViewportSize({ width: 1440, height: 900 });
    await openDocument(page, "Horarios y sedes");
    await page.getByRole("button", { name: "Abrir visor" }).click();
    await expect(page).toHaveURL(/\/documentos\/horarios-y-sedes$/);
    const chunkList = page.getByTestId("chunk-list");
    await expect(chunkList.getByRole("button").first()).toBeVisible();
    await chunkList.getByRole("button", { name: "Seleccionar fragmento 1" }).click();
    await expect(page.getByTestId("selected-chunk-span")).toBeVisible();

    await expectNoHorizontalScroll(page);
    expect(errors).toEqual([]);
  });

  for (const theme of ["light", "dark"] as const) {
    test(`has no serious axe violations in the ${theme} theme`, async ({ page }) => {
      await page.addInitScript((value: string) => {
        window.localStorage.setItem("theme", value);
      }, theme);
      await login(page, "recepcion", E2E_PASSWORDS.recepcion);
      await page.getByRole("link", { name: "Documentos" }).click();
      await expect(page.getByTestId("document-table").locator("tbody tr")).toHaveCount(16);
      await expectNoSeriousA11y(page);
    });
  }
  test("an admin uploads the poisoned fixture and deletes it after confirmation", async ({
    page,
  }) => {
    const errors = trackConsoleErrors(page);
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Documentos" }).click();
    await expect(page.getByTestId("document-table").locator("tbody tr")).toHaveCount(16);

    await page.getByRole("button", { name: "Ingerir documento" }).click();
    const dialog = page.getByRole("dialog").last();
    await dialog.getByLabel(/Archivo/).setInputFiles(POISONED_FIXTURE);
    await dialog.getByRole("button", { name: "Ingerir", exact: true }).click();
    await expect(page.getByTestId("toast").filter({ hasText: "El documento quedó en cuarentena." }).first()).toBeVisible();

    const table = page.getByTestId("document-table");
    await expect(table.getByText("Promociones y beneficios")).toBeVisible();
    await expect(table.getByText("En cuarentena")).toBeVisible();

    await openDocument(page, "Promociones y beneficios");
    await page
      .getByTestId("document-drawer")
      .getByRole("button", { name: "Eliminar documento" })
      .click();
    await expect(page.getByTestId("document-drawer")).toBeVisible();
    await page.getByRole("dialog").last().getByRole("button", { name: "Eliminar documento" }).click();
    await expect(page.getByTestId("toast").filter({ hasText: "Documento eliminado." }).first()).toBeVisible();
    await expect(table.getByRole("row").filter({ hasText: "Promociones y beneficios" })).toContainText(
      "Eliminado",
    );

    await expectNoHorizontalScroll(page);
    expect(errors).toEqual([]);
  });

});
