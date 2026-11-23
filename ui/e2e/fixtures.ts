import { expect, test as base } from "@playwright/test";

import {
  expectNoHorizontalScroll,
  expectNoSeriousA11y,
  login,
  trackConsoleErrors,
} from "./helpers";

export { expect, expectNoHorizontalScroll, expectNoSeriousA11y, login, trackConsoleErrors };

/**
 * Every e2e spec starts from this fixture (T19): a test fails on uncaught
 * page errors, CSP violations, React warnings or console errors. HTTP resource
 * errors are ignored because several specs deliberately stub 4xx/5xx states.
 */
export const test = base.extend<{ consoleGuard: void }>({
  consoleGuard: [
    async ({ page }, use) => {
      const problems: string[] = [];
      page.on("pageerror", (error) => problems.push(`pageerror: ${error.message}`));
      page.on("console", (message) => {
        const text = message.text();
        if (message.type() === "error" && !text.includes("Failed to load resource")) {
          problems.push(`console.error: ${text}`);
        }
        if (text.includes("Refused to")) {
          problems.push(`csp: ${text}`);
        }
        if (message.type() === "warning" && /React|Warning:/.test(text)) {
          problems.push(`react warning: ${text}`);
        }
      });
      await use();
      expect(problems, `Console problems detected:\n${problems.join("\n")}`).toEqual([]);
    },
    { auto: true },
  ],
});
