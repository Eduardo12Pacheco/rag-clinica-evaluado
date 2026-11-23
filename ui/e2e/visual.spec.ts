import { expect, login, test } from "./fixtures";
import { E2E_PASSWORDS } from "./config";

const LIMPIEZA = "¿Cuánto cuesta la limpieza dental?";
const linuxOnly = process.platform !== "linux";

async function mask(page: import("@playwright/test").Page) {
  return [page.locator("[data-volatile]")];
}

for (const theme of ["light", "dark"] as const) {
  test.describe(`visual regression (${theme})`, () => {
    test.skip(linuxOnly, "Snapshot baselines are committed for Linux only");
    test.beforeEach(async ({ page }) => {
      await page.addInitScript((value: string) => {
        window.localStorage.setItem("theme", value);
      }, theme);
      await login(page, "admin", E2E_PASSWORDS.admin);
    });

    test(`playground answered (${theme})`, async ({ page }) => {
      await page.getByRole("textbox", { name: "Pregunta", exact: true }).fill(LIMPIEZA);
      await page.getByRole("button", { name: "Preguntar", exact: true }).click();
      await expect(page.getByTestId("answer-text")).toContainText("$40.00");
      await expect(page.getByText("Respondida")).toBeVisible();
      await expect(page).toHaveScreenshot(`playground-answered-${theme}.png`, {
        animations: "disabled",
        caret: "hide",
        maxDiffPixelRatio: 0.002,
        mask: await mask(page),
      });
    });

    test(`documentos (${theme})`, async ({ page }) => {
      await page.goto("/documentos");
      await expect(page.getByTestId("document-table").locator("tbody tr").first()).toBeVisible();
      await expect(page.getByRole("heading", { name: "Documentos", level: 1 })).toBeVisible();
      await expect(page).toHaveScreenshot(`documentos-${theme}.png`, {
        animations: "disabled",
        caret: "hide",
        maxDiffPixelRatio: 0.002,
        mask: await mask(page),
      });
    });

    test(`experimentos detail (${theme})`, async ({ page }) => {
      await page.goto("/experimentos");
      await expect(page.getByTestId("experiment-detail")).toBeVisible();
      await expect(page.getByText("Mejor configuración")).toBeVisible();
      await expect(page).toHaveScreenshot(`experimentos-detail-${theme}.png`, {
        animations: "disabled",
        caret: "hide",
        maxDiffPixelRatio: 0.002,
        mask: await mask(page),
      });
    });

    test(`evaluacion (${theme})`, async ({ page }) => {
      await page.goto("/evaluacion");
      await expect(page.getByText("Tasa de aprobación")).toBeVisible();
      await expect(page.getByText("Escenarios")).toBeVisible();
      await expect(page).toHaveScreenshot(`evaluacion-${theme}.png`, {
        animations: "disabled",
        caret: "hide",
        maxDiffPixelRatio: 0.002,
        mask: await mask(page),
      });
    });
  });
}
