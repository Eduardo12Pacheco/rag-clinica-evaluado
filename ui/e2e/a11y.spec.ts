import { expect, test, expectNoSeriousA11y, login } from "./fixtures";
import { E2E_PASSWORDS } from "./config";

const APP_ROUTES = [
  { path: "/", heading: "Playground" },
  { path: "/documentos", heading: "Documentos" },
  { path: "/experimentos", heading: "Experimentos" },
  { path: "/auditoria", heading: "Auditoría" },
  { path: "/trazas", heading: "Trazas" },
  { path: "/evaluacion", heading: "Evaluación" },
  { path: "/ajustes", heading: "Ajustes" },
];

for (const theme of ["light", "dark"] as const) {
  test.describe(`accessibility (${theme})`, () => {
    test.beforeEach(async ({ page }) => {
      await page.addInitScript((value: string) => {
        window.localStorage.setItem("theme", value);
      }, theme);
    });

    test(`login has no serious axe violations (${theme})`, async ({ page }) => {
      await page.goto("/login");
      await expect(page.getByRole("heading", { name: "Ingresar a la consola" })).toBeVisible();
      await expectNoSeriousA11y(page);
    });

    test(`all app routes have no serious axe violations (${theme})`, async ({ page }) => {
      await login(page, "admin", E2E_PASSWORDS.admin);
      for (const route of APP_ROUTES) {
        await page.goto(route.path);
        await expect(page.getByRole("heading", { name: route.heading, level: 1 })).toBeVisible();
        await page.waitForLoadState("networkidle");
        await expectNoSeriousA11y(page);
      }
    });
  });
}
