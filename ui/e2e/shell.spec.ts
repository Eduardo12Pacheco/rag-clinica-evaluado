import { expect, test } from "./fixtures";

import { E2E_PASSWORDS } from "./config";
import { login, trackConsoleErrors } from "./fixtures";

test.describe("suite shell", () => {
  test("renders the canonical §10 shell with the active rail item and user avatar", async ({
    page,
  }) => {
    const errors = trackConsoleErrors(page);
    await login(page, "admin", E2E_PASSWORDS.admin);

    const nav = page.getByRole("navigation", { name: "Navegación principal" });
    await expect(nav.getByRole("img", { name: "Ceibo Dental" })).toHaveCount(0);
    await expect(page.getByRole("banner").getByRole("img", { name: "Ceibo Dental" })).toBeVisible();

    const viewport = page.viewportSize();
    const headerBox = await page.getByRole("banner").boundingBox();
    const navBox = await nav.boundingBox();
    expect(viewport).not.toBeNull();
    expect(headerBox).not.toBeNull();
    expect(navBox).not.toBeNull();
    if (viewport != null && headerBox != null && navBox != null) {
      expect(headerBox.x).toBe(0);
      expect(headerBox.width).toBe(viewport.width);
      expect(headerBox.y).toBe(0);
      expect(navBox.width).toBe(64);
      expect(Math.abs(navBox.y - (headerBox.y + headerBox.height))).toBeLessThanOrEqual(1);
    }

    const pill = page.getByTestId("model-status");
    await expect(pill).toContainText("Modelo demo · determinista");
    await expect(pill.locator(".bg-success")).toBeVisible();

    const triggerBox = await page.getByTestId("command-trigger").boundingBox();
    expect(triggerBox).not.toBeNull();
    if (viewport != null && triggerBox != null) {
      const expectedWidth = Math.min(420, viewport.width * 0.36);
      expect(Math.abs(triggerBox.width - expectedWidth)).toBeLessThanOrEqual(1);
      expect(Math.abs(triggerBox.x + triggerBox.width / 2 - viewport.width / 2)).toBeLessThanOrEqual(1);
      expect(triggerBox.height).toBe(36);
    }

    const themeToggle = page.getByRole("button", { name: "Cambiar tema" });
    const themeBox = await themeToggle.boundingBox();
    expect(themeBox?.width).toBe(36);
    expect(themeBox?.height).toBe(36);

    const userTrigger = page.getByRole("button", { name: /admin — Menú de usuario/ });
    await expect(userTrigger).toContainText("A");
    await expect(userTrigger).toContainText("admin");
    await expect(userTrigger.locator("svg.lucide-chevron-down")).toBeVisible();

    const activeLink = nav.getByRole("link", { name: "Playground" });
    const activeBox = await activeLink.boundingBox();
    const barBox = await activeLink.getByTestId("nav-active-bar").boundingBox();
    expect(activeBox).not.toBeNull();
    expect(barBox).not.toBeNull();
    if (activeBox != null && barBox != null && navBox != null) {
      expect(activeBox.height).toBe(44);
      expect(barBox.height).toBe(20);
      expect(barBox.width).toBe(3);
      expect(Math.abs(barBox.x - navBox.x)).toBeLessThanOrEqual(1);
      expect(Math.abs(barBox.y + barBox.height / 2 - (activeBox.y + activeBox.height / 2))).toBeLessThanOrEqual(1);
    }

    await page.getByRole("button", { name: "Expandir menú" }).click();
    await expect(nav).toHaveCSS("width", "220px");
    await page.reload();
    await expect(page.getByRole("navigation", { name: "Navegación principal" })).toHaveCSS(
      "width",
      "220px",
    );
    expect(errors).toEqual([]);
  });
});
