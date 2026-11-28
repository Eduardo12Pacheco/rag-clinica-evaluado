/** Shared numeric formatters for metric and experiment screens. */
export function formatMetric(value: number | undefined, digits = 4): string {
  if (value == null || Number.isNaN(value)) {
    return "—";
  }
  return value.toFixed(digits);
}

export function formatPercent(value: number | undefined): string {
  if (value == null || Number.isNaN(value)) {
    return "—";
  }
  return `${(value * 100).toFixed(1)}%`;
}

export function formatSignedDelta(value: number): string {
  const rounded = value.toFixed(4);
  return value > 0 ? `+${rounded}` : rounded;
}

export function deltaTone(value: number): "success" | "danger" | "muted" {
  if (value > 0.00005) {
    return "success";
  }
  if (value < -0.00005) {
    return "danger";
  }
  return "muted";
}

export function formatCi(low: number, high: number, digits = 4): string {
  return `${low.toFixed(digits)} – ${high.toFixed(digits)}`;
}

export function formatMilliseconds(value: number | undefined, digits = 1): string {
  if (value == null || Number.isNaN(value)) {
    return "—";
  }
  return `${value.toFixed(digits)} ms`;
}

export function formatRunDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("es-EC", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}
