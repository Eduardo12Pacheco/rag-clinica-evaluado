import { expect, login, test } from "./fixtures";
import { E2E_PASSWORDS } from "./config";

test.describe("keyboard navigation", () => {
  test("Tab reaches primary controls with a visible focus ring", async ({ page }) => {
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.goto("/documentos");
    await expect(page.getByRole("heading", { name: "Documentos", level: 1 })).toBeVisible();

    const focused: string[] = [];
    for (let index = 0; index < 14; index += 1) {
      await page.keyboard.press("Tab");
      const state = await page.evaluate(() => {
        const element = document.activeElement;
        if (element == null || element === document.body) {
          return null;
        }
        const style = window.getComputedStyle(element);
        return {
          label:
            element.getAttribute("aria-label") ??
            element.textContent?.trim().slice(0, 40) ??
            element.tagName,
          ring: style.boxShadow,
        };
      });
      if (state != null) {
        focused.push(state.label);
        expect(state.ring, `focus ring for ${state.label}`).not.toBe("none");
      }
    }
    expect(focused.length).toBeGreaterThan(5);
  });

  test("Esc closes the command palette, a drawer and a dialog", async ({ page }) => {
    await login(page, "admin", E2E_PASSWORDS.admin);

    await page.keyboard.press("Control+k");
    await expect(page.getByPlaceholder("Escriba un comando o una pregunta…")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByPlaceholder("Escriba un comando o una pregunta…")).toBeHidden();

    await page.goto("/documentos");
    await page.getByRole("row", { name: /Servicios y precios/ }).click();
    await expect(page.getByRole("dialog", { name: "Servicios y precios" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog", { name: "Servicios y precios" })).toBeHidden();

    await page.getByRole("button", { name: "Ingerir documento" }).click();
    await expect(page.getByRole("dialog", { name: "Ingerir documento" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog", { name: "Ingerir documento" })).toBeHidden();
  });

  test("Ctrl+K navigates and j/k moves through table rows", async ({ page }) => {
    await login(page, "admin", E2E_PASSWORDS.admin);
    await page.keyboard.press("Control+k");
    await page.getByText("Ir a Ajustes").click();
    await expect(page.getByRole("heading", { name: "Ajustes", level: 1 })).toBeVisible();

    await page.goto("/documentos");
    const rows = page.getByTestId("document-table").locator("tbody tr");
    await expect(rows.first()).toBeVisible();
    await rows.first().focus();
    await page.keyboard.press("j");
    await expect(rows.nth(1)).toBeFocused();
    await page.keyboard.press("j");
    await expect(rows.nth(2)).toBeFocused();
    await page.keyboard.press("k");
    await expect(rows.nth(1)).toBeFocused();
  });
});
