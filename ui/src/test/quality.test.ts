import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { API_ENDPOINTS } from "../api/types";

const uiRoot = process.cwd();
const srcRoot = resolve(uiRoot, "src");
const repoRoot = resolve(uiRoot, "..");

function walk(directory: string): string[] {
  const files: string[] = [];
  for (const entry of readdirSync(directory)) {
    const full = join(directory, entry);
    if (statSync(full).isDirectory()) {
      files.push(...walk(full));
    } else {
      files.push(full);
    }
  }
  return files;
}

const sourceFiles = walk(srcRoot).filter(
  (file) => /\.(ts|tsx)$/.test(file) && !file.includes("/test/") && !/\.test\.(ts|tsx)$/.test(file),
);
const tsxFiles = sourceFiles.filter((file) => file.endsWith(".tsx"));
const JSX_LITERAL = />\s*([^<>{}]*[A-Za-zÁÉÍÓÚÜÑáéíóúüñ][^<>{}]*)\s*</;

describe("UI source rules", () => {
  it("has no inline JSX text literals (all strings come from es-EC.ts)", () => {
    const offenders: string[] = [];
    for (const file of tsxFiles) {
      const source = readFileSync(file, "utf8");
      for (const [index, line] of source.split("\n").entries()) {
        if (JSX_LITERAL.test(line)) {
          offenders.push(`${file}:${index + 1}: ${line.trim()}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  it("routes numeric formatting through the shared format module", () => {
    const offenders = sourceFiles.filter(
      (file) => !file.endsWith("/lib/format.ts") && readFileSync(file, "utf8").includes("toFixed("),
    );
    expect(offenders).toEqual([]);
  });

  it("has no raw hex colours outside tokens.css", () => {
    const offenders: string[] = [];
    for (const file of sourceFiles) {
      const source = readFileSync(file, "utf8");
      for (const [index, line] of source.split("\n").entries()) {
        if (/#[0-9a-fA-F]{3,8}\b/.test(line) && !line.includes("tokens.css")) {
          offenders.push(`${file}:${index + 1}: ${line.trim()}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  it("loads the synchronous theme bootstrap before the app bundle", () => {
    const html = readFileSync(join(uiRoot, "index.html"), "utf8");
    const themeScript = html.indexOf("/theme-init.js");
    const moduleScript = html.indexOf("/src/main.tsx");
    expect(themeScript).toBeGreaterThan(-1);
    expect(themeScript).toBeLessThan(moduleScript);
    const bootstrap = readFileSync(join(uiRoot, "public", "theme-init.js"), "utf8");
    expect(bootstrap).toContain("localStorage.getItem(\"theme\")");
    expect(bootstrap).toContain('setAttribute("data-theme"');
  });

  it("declares exactly the REST endpoints exposed by the OpenAPI snapshot", () => {
    const openapi = JSON.parse(
      readFileSync(join(repoRoot, "tests", "fixtures", "openapi.json"), "utf8"),
    ) as { paths: Record<string, unknown> };
    expect([...API_ENDPOINTS].sort()).toEqual(Object.keys(openapi.paths).sort());
  });
});
