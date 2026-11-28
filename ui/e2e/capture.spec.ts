import { mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, login, test } from "./fixtures";
import { E2E_PASSWORDS } from "./config";

const REPO_ROOT = resolve(fileURLToPath(new URL(".", import.meta.url)), "..", "..");
const SHOTS = resolve(REPO_ROOT, "docs", "assets", "screenshots");
const LIMPIEZA = "¿Cuánto cuesta la limpieza dental?";
const VALORACION = "¿Cuánto cuesta la consulta de valoración?";

test.use({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 2,
});

async function shot(page: import("@playwright/test").Page, name: string, theme: string) {
  mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: resolve(SHOTS, `${name}-${theme}.png`), fullPage: false });
}

async function setTheme(page: import("@playwright/test").Page, theme: string) {
  await page.evaluate((value: string) => {
    window.localStorage.setItem("theme", value);
    document.documentElement.setAttribute("data-theme", value);
  }, theme);
}

async function appShots(page: import("@playwright/test").Page, theme: string) {
  await page.goto("/");
  await page.getByRole("textbox", { name: "Pregunta", exact: true }).fill(LIMPIEZA);
  await page.getByRole("button", { name: "Preguntar", exact: true }).click();
  await expect(page.getByTestId("answer-text")).toContainText("$40.00");
  await shot(page, "playground", theme);

  await page.getByRole("button", { name: /^Fuente 1:/ }).first().click();
  await expect(page.getByTestId("source-panel")).toBeVisible();
  await expect(page.getByTestId("source-text").locator("mark")).toBeVisible();
  await shot(page, "playground-cita", theme);
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("source-panel")).toBeHidden();

  await page.goto("/documentos");
  await expect(page.getByTestId("document-table").locator("tbody tr").first()).toBeVisible();
  await shot(page, "documentos", theme);

  await page.goto("/experimentos");
  await expect(page.getByTestId("experiment-detail")).toBeVisible();
  await shot(page, "experimentos", theme);

  await page.goto("/auditoria");
  await expect(page.getByTestId("audit-table").locator("tbody tr").first()).toBeVisible();
  await shot(page, "auditoria", theme);

  await page.goto("/");
  await page.getByRole("textbox", { name: "Pregunta", exact: true }).fill(VALORACION);
  await page.getByRole("button", { name: "Preguntar", exact: true }).click();
  await expect(page.getByTestId("answer-text")).toContainText("$25.00");

  await page.goto("/trazas");
  await expect(page.getByRole("heading", { name: "Trazas", level: 1 })).toBeVisible();
  await expect(page.getByTestId("trace-list-loading")).toBeHidden();
  await shot(page, "trazas", theme);

  await page.goto("/evaluacion");
  await expect(page.getByText("Tasa de aprobación")).toBeVisible();
  await shot(page, "evaluacion", theme);

  await page.goto("/ajustes");
  await expect(page.getByText("Modelo", { exact: true })).toBeVisible();
  await shot(page, "ajustes", theme);
}

test("@capture captures every screen in both themes", async ({
  page,
}) => {
  test.setTimeout(180_000);
  await page.goto("/login");
  await setTheme(page, "light");
  await page.reload();
  await expect(page.getByRole("heading", { name: "Ingresar a la consola" })).toBeVisible();
  await shot(page, "login", "light");

  await login(page, "admin", E2E_PASSWORDS.admin);
  await setTheme(page, "light");
  await appShots(page, "light");

  await page.getByRole("button", { name: /Menú de usuario/ }).click();
  await page.getByRole("menuitem", { name: "Cerrar sesión" }).click();
  await page.goto("/login");
  await setTheme(page, "dark");
  await page.reload();
  await expect(page.getByRole("heading", { name: "Ingresar a la consola" })).toBeVisible();
  await shot(page, "login", "dark");

  await login(page, "admin", E2E_PASSWORDS.admin);
  await setTheme(page, "dark");
  await appShots(page, "dark");

  await page.close();
});
