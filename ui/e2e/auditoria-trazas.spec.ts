import { expect, test } from "./fixtures";

import { E2E_PASSWORDS } from "./config";
import {
  expectNoHorizontalScroll,
  expectNoSeriousA11y,
  login,
  trackConsoleErrors,
} from "./fixtures";

const LIMPIEZA = "¿Cuánto cuesta la limpieza dental?";

async function ask(page: import("@playwright/test").Page): Promise<void> {
  await page.getByRole("textbox", { name: "Pregunta", exact: true }).fill(LIMPIEZA);
  await page.getByRole("button", { name: "Preguntar", exact: true }).click();
  await expect(page.getByTestId("answer-text")).toContainText("$40.00");
}

test.describe("auditoria y trazas", () => {
  test("traces a playground run and shows an intact audit chain", async ({ page }) => {
    const errors = trackConsoleErrors(page);
    await login(page, "recepcion", E2E_PASSWORDS.recepcion);
    await ask(page);

    await page.getByRole("link", { name: "Trazas" }).click();
    await expect(
      page.getByTestId("trace-list").getByText("¿Cuánto cuesta la limpieza dental?").first(),
    ).toBeVisible();
    const detail = page.getByTestId("trace-detail");
    await expect(detail).toBeVisible();
    await expect(detail.getByText("guard_input")).toBeVisible();
    await expect(detail.getByText("finalize")).toBeVisible();
    await expect(detail.getByText("Llamadas al modelo")).toBeVisible();

    await page.getByRole("link", { name: "Auditoría" }).click();
    await expect(page.getByTestId("chain-status")).toContainText("Cadena íntegra");
    await expect(page.getByTestId("audit-table").locator("tbody tr").first()).toBeVisible();

    await expectNoHorizontalScroll(page);
    expect(errors).toEqual([]);
  });

  for (const theme of ["light", "dark"] as const) {
    test(`has no serious axe violations in auditoria and trazas (${theme})`, async ({ page }) => {
      await page.addInitScript((value: string) => {
        window.localStorage.setItem("theme", value);
      }, theme);
      await login(page, "recepcion", E2E_PASSWORDS.recepcion);
      await ask(page);

      await page.getByRole("link", { name: "Trazas" }).click();
      await expect(page.getByTestId("trace-detail")).toBeVisible();
      await expectNoHorizontalScroll(page);
      await expectNoSeriousA11y(page);

      await page.getByRole("link", { name: "Auditoría" }).click();
      await expect(page.getByTestId("chain-status")).toContainText("Cadena íntegra");
      await expectNoHorizontalScroll(page);
      await expectNoSeriousA11y(page);
    });
  }
});
