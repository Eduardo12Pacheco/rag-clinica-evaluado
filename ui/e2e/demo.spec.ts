import { mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, login, test } from "./fixtures";
import { E2E_PASSWORDS } from "./config";

const REPO_ROOT = resolve(fileURLToPath(new URL(".", import.meta.url)), "..", "..");
const VIDEO = resolve(REPO_ROOT, "ui", "test-results", "demo-signature.webm");
const LIMPIEZA = "¿Cuánto cuesta la limpieza dental?";

test.use({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 2,
  video: { mode: "on", size: { width: 1440, height: 900 } },
});

/**
 * Signature-flow recording for `docs/assets/demo.gif` (T29): ask a question,
 * read the cited answer, open citation [1] and highlight the exact source span.
 */
test("@capture records the Playground citation flow for the demo GIF", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/login");
  await login(page, "admin", E2E_PASSWORDS.admin);

  await page.getByRole("textbox", { name: "Pregunta", exact: true }).fill(LIMPIEZA);
  await page.getByRole("button", { name: "Preguntar", exact: true }).click();
  await expect(page.getByTestId("answer-text")).toContainText("$40.00");
  await page.waitForTimeout(1_200);

  await page.getByRole("button", { name: "Fuente 1: Servicios y precios" }).click();
  const source = page.getByTestId("source-panel");
  await expect(source).toBeVisible();
  await expect(source.locator("mark")).toContainText("Limpieza dental (profilaxis)");
  await page.waitForTimeout(2_500);

  await page.getByRole("button", { name: "Cerrar panel" }).click();
  await expect(source).toHaveCount(0);
  await page.waitForTimeout(800);

  const video = page.video();
  await page.close();
  if (video != null) {
    mkdirSync(resolve(REPO_ROOT, "ui", "test-results"), { recursive: true });
    await video.saveAs(VIDEO);
  }
});
