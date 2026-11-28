import { expect, test } from "./fixtures";

import { E2E_PASSWORDS } from "./config";
import { login, trackConsoleErrors } from "./fixtures";

test.describe("suite shell", () => {
  test("renders one canonical logo, a collapsed rail, a demo model pill and a centred search", async ({
    page,
  }) => {
    const errors = trackConsoleErrors(page);
    await login(page, "admin", E2E_PASSWORDS.admin);

    const nav = page.getByRole("navigation", { name: "Navegación principal" });
    await expect(nav.getByRole("img", { name: "Ceibo Dental" })).toHaveCount(0);
    await expect(page.getByRole("banner").getByRole("img", { name: "Ceibo Dental" })).toBeVisible();

    const navBox = await nav.boundingBox();
    expect(navBox?.width).toBe(64);

    const pill = page.getByTestId("model-status");
    await expect(pill).toContainText("Modelo demo · determinista");
    await expect(pill.locator(".bg-success")).toBeVisible();

    const headerBox = await page.getByRole("banner").boundingBox();
    const triggerBox = await page.getByTestId("command-trigger").boundingBox();
    expect(headerBox).not.toBeNull();
    expect(triggerBox).not.toBeNull();
    if (headerBox != null && triggerBox != null) {
      expect(Math.abs(triggerBox.x + triggerBox.width / 2 - (headerBox.x + headerBox.width / 2))).toBeLessThanOrEqual(1);
    }

    await page.getByRole("button", { name: "Expandir navegación" }).click();
    await expect(nav).toHaveCSS("width", "220px");
    await page.reload();
    await expect(page.getByRole("navigation", { name: "Navegación principal" })).toHaveCSS(
      "width",
      "220px",
    );
    expect(errors).toEqual([]);
  });
});
