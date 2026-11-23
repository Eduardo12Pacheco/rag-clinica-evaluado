import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

import { contrastRatio, mix, parseTokens, type Theme } from "./contrast";

const tokensCss = readFileSync(resolve(process.cwd(), "src/styles/tokens.css"), "utf8");

const tokens = parseTokens(tokensCss);

const BODY_PAIRS: [string, string][] = [
  ["text", "bg"],
  ["text", "surface"],
  ["text", "surface-2"],
  ["text-muted", "bg"],
  ["text-muted", "surface"],
  ["text-muted", "surface-2"],
  ["text-subtle", "surface"],
  ["accent-fg", "accent"],
];

const UI_PAIRS: [string, string][] = [
  ["accent", "surface"],
  ["accent", "bg"],
];

const SEMANTIC = ["success", "warning", "danger", "info"] as const;

function token(theme: Theme, name: string): string {
  const value = tokens[theme][name];
  if (!value) {
    throw new Error(`Missing token --${name} in ${theme} theme`);
  }
  return value;
}

describe.each<Theme>(["light", "dark"])("WCAG AA contrast (%s theme)", (theme) => {
  it.each(BODY_PAIRS)("%s on %s meets 4.5:1", (foreground, background) => {
    expect(contrastRatio(token(theme, foreground), token(theme, background))).toBeGreaterThanOrEqual(
      4.5,
    );
  });

  it.each(UI_PAIRS)("%s on %s meets 3:1 for UI", (foreground, background) => {
    expect(contrastRatio(token(theme, foreground), token(theme, background))).toBeGreaterThanOrEqual(3);
  });

  it.each(SEMANTIC)("%s text on its soft background meets 4.5:1", (name) => {
    const soft = mix(token(theme, name), token(theme, "surface"), 12);
    const foreground =
      theme === "light" ? mix(token(theme, name), token(theme, "text"), 70) : token(theme, name);
    expect(contrastRatio(foreground, soft)).toBeGreaterThanOrEqual(4.5);
  });

  it.each(SEMANTIC)("%s base on its soft background meets 3:1 for UI", (name) => {
    const soft = mix(token(theme, name), token(theme, "surface"), 12);
    expect(contrastRatio(token(theme, name), soft)).toBeGreaterThanOrEqual(3);
  });
});
