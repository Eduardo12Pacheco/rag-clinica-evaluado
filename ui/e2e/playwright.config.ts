import { defineConfig, devices } from "@playwright/test";

import { E2E_BASE_URL } from "./config";

/** Playwright config for the UI e2e suites (T16+). */
export default defineConfig({
  testDir: ".",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  globalSetup: "./global-setup.ts",
  reporter: [["list"]],
  snapshotPathTemplate: "__screenshots__/{testFilePath}/{arg}{ext}",
  use: {
    baseURL: E2E_BASE_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    ...devices["Desktop Chrome"],
    viewport: { width: 1280, height: 800 },
  },
  projects: [
    {
      name: "readonly",
      testMatch: [
        "a11y.spec.ts",
        "states.spec.ts",
        "keyboard.spec.ts",
        "visual.spec.ts",
      ],
    },
    {
      name: "capture",
      testMatch: ["capture.spec.ts", "demo.spec.ts"],
    },
    {
      name: "behavior",
      testMatch: [
        "login.spec.ts",
        "shell.spec.ts",
        "playground.spec.ts",
        "experimentos.spec.ts",
        "evaluacion.spec.ts",
        "auditoria-trazas.spec.ts",
      ],
      dependencies: ["readonly"],
    },
    {
      name: "mutating",
      testMatch: ["documentos.spec.ts", "ajustes.spec.ts"],
      dependencies: ["behavior"],
    },
  ],
});
