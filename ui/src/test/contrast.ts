/** WCAG contrast helpers used by the token unit test (DESIGN §2). */

export type Rgb = [number, number, number];
export type Theme = "light" | "dark";

const HEX = /^#[0-9a-fA-F]{6}$/;

export function hexToRgb(value: string): Rgb {
  if (!HEX.test(value)) {
    throw new Error(`Not a hex colour: ${value}`);
  }
  return [
    Number.parseInt(value.slice(1, 3), 16) / 255,
    Number.parseInt(value.slice(3, 5), 16) / 255,
    Number.parseInt(value.slice(5, 7), 16) / 255,
  ];
}

function linear(channel: number): number {
  return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
}

export function luminance(rgb: Rgb): number {
  const [r, g, b] = rgb.map(linear) as Rgb;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(foreground: string, background: string): number {
  const a = luminance(hexToRgb(foreground));
  const b = luminance(hexToRgb(background));
  const lighter = Math.max(a, b);
  const darker = Math.min(a, b);
  return (lighter + 0.05) / (darker + 0.05);
}

/** `color-mix(in srgb, foreground <pct>%, background)` for two hex colours. */
export function mix(foreground: string, background: string, foregroundPercent: number): string {
  const first = hexToRgb(foreground);
  const second = hexToRgb(background);
  const pct = foregroundPercent / 100;
  const channels = first.map((channel, index) => channel * pct + (second[index] ?? 0) * (1 - pct));
  return `#${channels
    .map((channel) => Math.round(channel * 255).toString(16).padStart(2, "0"))
    .join("")}`;
}

function declarations(block: string): Record<string, string> {
  const tokens: Record<string, string> = {};
  for (const match of block.matchAll(/--([\w-]+):\s*([^;]+);/g)) {
    const name = match[1];
    const value = match[2]?.trim();
    if (name && value && HEX.test(value)) {
      tokens[name] = value;
    }
  }
  return tokens;
}

export function parseTokens(css: string): Record<Theme, Record<string, string>> {
  const root = css.match(/:root\s*\{([^}]*)\}/);
  const dark = css.match(/\[data-theme="dark"\]\s*\{([^}]*)\}/);
  if (!root || !dark) {
    throw new Error("tokens.css must define :root and [data-theme=\"dark\"] blocks");
  }
  return { light: declarations(root[1] ?? ""), dark: declarations(dark[1] ?? "") };
}
