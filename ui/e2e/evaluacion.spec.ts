import { expect, test } from "./fixtures";

import { E2E_PASSWORDS } from "./config";
import {
  expectNoHorizontalScroll,
  expectNoSeriousA11y,
  login,
  trackConsoleErrors,
} from "./fixtures";

async function openEvaluacion(page: import("@playwright/test").Page): Promise<void> {
  await login(page, "recepcion", E2E_PASSWORDS.recepcion);
  await page.getByRole("link", { name: "Evaluación" }).click();
}

test.describe("evaluacion", () => {
  test("runs the quick evaluation and renders KPIs, 40 scenarios and the drawer", async ({
    page,
  }) => {
    const errors = trackConsoleErrors(page);
    await openEvaluacion(page);

    await page.getByRole("button", { name: "Ejecutar evaluación" }).click();
    const progress = page.getByTestId("eval-progress");
    await expect(progress).toBeVisible();

    const cards = page.getByTestId("eval-stat-cards");
    await expect(cards).toBeVisible({ timeout: 60_000 });
    await expect(cards.getByText("Tasa de aprobación")).toBeVisible();
    await expect(cards.getByText("Fidelidad")).toBeVisible();
    const leaks = cards.getByText("Fugas").locator("..").locator("..");
    await expect(leaks).toContainText("0");
    await expect(page.getByTestId("eval-metrics")).toBeVisible();
    const plot = page.getByTestId("eval-forest-plot");
    await expect(plot.getByText("Recuperación")).toBeVisible();
    await expect(plot.getByText("Seguridad y abstención")).toBeVisible();
    await expect(plot.locator("[data-forest-row]")).toHaveCount(12);

    const table = page.getByTestId("scenario-table");
    await expect(table.locator("tbody tr")).toHaveCount(40);
    await table.getByRole("button", { name: "Control de acceso" }).click();
    await expect(table.locator("tbody tr")).toHaveCount(5);

    await table.locator("tbody tr").first().click();
    const drawer = page.getByTestId("scenario-drawer");
    await expect(drawer).toBeVisible();
    await expect(drawer.getByText("Respuesta")).toBeVisible();
    await expect(drawer.getByText("Fragmentos dorados")).toBeVisible();

    await expectNoHorizontalScroll(page);
    expect(errors).toEqual([]);
  });

  for (const theme of ["light", "dark"] as const) {
    test(`has no serious axe violations and fits 1280x800 (${theme})`, async ({ page }) => {
      await page.addInitScript((value: string) => {
        window.localStorage.setItem("theme", value);
      }, theme);
      await openEvaluacion(page);
      await expect(page.getByTestId("eval-stat-cards")).toBeVisible({ timeout: 60_000 });
      await expectNoHorizontalScroll(page);
      await expectNoSeriousA11y(page);
    });
  }
});
