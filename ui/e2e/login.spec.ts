import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { expect, test } from "./fixtures";

import { E2E_PASSWORDS } from "./config";

function trackConsoleErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error" && !message.text().includes("Failed to load resource")) {
      errors.push(message.text());
    }
  });
  page.on("pageerror", (error) => errors.push(error.message));
  return errors;
}

async function login(page: Page, password: string): Promise<void> {
  await page.getByLabel("Usuario").fill("recepcion");
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Ingresar" }).click();
}

test.describe("login", () => {
  test("wrong password shows the error banner without console errors", async ({ page }) => {
    const errors = trackConsoleErrors(page);
    await page.goto("/login");
    await login(page, "definitely-wrong");
    await expect(page.getByRole("alert")).toContainText("Usuario o contraseña incorrectos.");
    await expect(page).toHaveURL(/\/login$/);
    expect(errors).toEqual([]);
  });

  test("correct login lands on the shell", async ({ page }) => {
    const errors = trackConsoleErrors(page);
    await page.goto("/login");
    await login(page, E2E_PASSWORDS.recepcion);
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("navigation", { name: "Navegación principal" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Playground" })).toBeVisible();
    await expect(page.getByText("Ceibo Dental").first()).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("theme toggle persists after reload with no flash at DOMContentLoaded", async ({ page }) => {
    await page.goto("/login");
    await login(page, E2E_PASSWORDS.recepcion);
    await expect(page.getByRole("navigation", { name: "Navegación principal" })).toBeVisible();

    const before = await page.evaluate(() =>
      document.documentElement.getAttribute("data-theme"),
    );
    await page.getByRole("button", { name: "Cambiar tema" }).click();
    const after = await page.evaluate(() => document.documentElement.getAttribute("data-theme"));
    expect(after).not.toBe(before);

    await page.addInitScript(() => {
      window.addEventListener("DOMContentLoaded", () => {
        (window as unknown as { __themeAtLoad?: string }).__themeAtLoad =
          document.documentElement.getAttribute("data-theme") ?? "";
      });
    });
    await page.reload();
    await expect(page.getByRole("navigation", { name: "Navegación principal" })).toBeVisible();
    const themeAtLoad = await page.evaluate(
      () => (window as unknown as { __themeAtLoad?: string }).__themeAtLoad,
    );
    expect(themeAtLoad).toBe(after);
  });

  for (const theme of ["light", "dark"] as const) {
    test(`axe has no serious or critical violations on /login (${theme})`, async ({ page }) => {
      await page.addInitScript((value: string) => {
        window.localStorage.setItem("theme", value);
      }, theme);
      await page.goto("/login");
      await expect(page.getByRole("heading", { name: "Ingresar a la consola" })).toBeVisible();
      const results = await new AxeBuilder({ page }).analyze();
      const serious = results.violations.filter(
        (violation) => violation.impact === "serious" || violation.impact === "critical",
      );
      expect(serious).toEqual([]);
    });
  }
});
