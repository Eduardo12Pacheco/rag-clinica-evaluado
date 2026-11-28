import { expect, test } from "./fixtures";

import { E2E_PASSWORDS } from "./config";
import {
  expectNoHorizontalScroll,
  expectNoSeriousA11y,
  login,
  trackConsoleErrors,
} from "./fixtures";

test.describe("experimentos", () => {
  test("shows the seeded run, four stat cards, sorting and comparison deltas", async ({ page }) => {
    const errors = trackConsoleErrors(page);
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Experimentos" }).click();

    const list = page.getByTestId("experiment-run-list");
    await expect(list.getByText("Completada").first()).toBeVisible();
    await expect(page.getByTestId("experiment-detail")).toBeVisible();

    const cards = page.getByTestId("experiment-detail");
    await expect(cards.getByText("Mejor configuración")).toBeVisible();
    await expect(cards.getByText("Corridas")).toBeVisible();

    const comparison = page.getByTestId("experiment-comparison");
    await expect(comparison.locator("tbody tr")).toHaveCount(4);
    await expect(comparison.locator("tbody tr").first()).toHaveClass(/bg-accent-soft/);

    await expect(page.getByTestId("factor-plot-chunking")).toContainText(/IC (sin solape|se solapa)/);
    await expect(page.getByTestId("factor-plot-chunking")).toContainText("Fijo · 400/80");
    await expect(page.getByText("Referencia: Markdown · 600")).toBeVisible();
    const deltaLabel = cards.getByText("Δ vs. configuración base");
    expect(await deltaLabel.evaluate((element) => getComputedStyle(element).whiteSpace)).toBe(
      "nowrap",
    );

    await comparison.getByRole("button", { name: /nDCG@5/ }).click();
    await expect(comparison.locator("tbody tr").first()).toContainText("Fijo · 400/80");
    await expect(comparison.locator("tbody tr").first()).toContainText("Híbrido");

    await page.getByRole("combobox", { name: "Comparar con…" }).click();
    await page.getByRole("option").nth(1).click();
    const compare = page.getByTestId("experiment-compare-view");
    await expect(compare).toBeVisible();
    await expect(compare.getByText("Δ (A − B)")).toBeVisible();

    const region = comparison.getByRole("region").first();
    const overflows = await region.evaluate(
      (element) => element.scrollWidth > element.clientWidth + 1,
    );
    expect(overflows).toBe(false);

    await comparison.getByRole("button", { name: "Más métricas" }).click();
    const expandedOverflows = await region.evaluate(
      (element) => element.scrollWidth > element.clientWidth + 1,
    );
    expect(expandedOverflows).toBe(false);

    await expectNoHorizontalScroll(page);
    expect(errors).toEqual([]);
  });

  test("creates a new quick run that reaches Completada", async ({ page }) => {
    const errors = trackConsoleErrors(page);
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.getByRole("link", { name: "Experimentos" }).click();
    const list = page.getByTestId("experiment-run-list");
    await expect(list.getByText("Completada").first()).toBeVisible();

    await page.getByRole("button", { name: "Nueva corrida" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByRole("button", { name: "Ejecutar", exact: true }).click();
    await expect(
      page.getByTestId("toast").filter({ hasText: "Corrida iniciada." }).first(),
    ).toBeVisible();
    await expect(list.getByText("Completada")).toHaveCount(2, { timeout: 60_000 });

    await expectNoHorizontalScroll(page);
    expect(errors).toEqual([]);
  });

  for (const theme of ["light", "dark"] as const) {
    test(`has no serious axe violations and fits 1280x800 (${theme})`, async ({ page }) => {
      await page.addInitScript((value: string) => {
        window.localStorage.setItem("theme", value);
      }, theme);
      await login(page, "admin", E2E_PASSWORDS.admin);
      await page.getByRole("link", { name: "Experimentos" }).click();
      await expect(page.getByTestId("experiment-detail")).toBeVisible();
      await expectNoHorizontalScroll(page);
      await expectNoSeriousA11y(page);
    });
  }
});
