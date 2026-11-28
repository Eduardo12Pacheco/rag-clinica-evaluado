/** Shared es-EC formatting helpers for every screen, chart axis and tooltip (DESIGN §10). */

const LOCALE = "es-EC";
const TIME_ZONE = "America/Guayaquil";

/** Non-breaking space required before percent/pp units. */
export const NBSP = "\u00a0";

function isValid(value: number | null | undefined): value is number {
  return value != null && !Number.isNaN(value);
}

export function formatNumber(value: number, maximumFractionDigits = 2): string {
  return new Intl.NumberFormat(LOCALE, { maximumFractionDigits }).format(value);
}

/** Fixed decimals with a comma (used by intervals and percentage-point deltas). */
export function formatFixed(value: number, digits: number): string {
  return new Intl.NumberFormat(LOCALE, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

export function formatInteger(value: number | null | undefined): string {
  if (!isValid(value)) {
    return "—";
  }
  return new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 }).format(value);
}

/** Metrics and scores: at most two decimals with a comma ("0,75"). */
export function formatMetric(value: number | null | undefined, digits = 2): string {
  if (!isValid(value)) {
    return "—";
  }
  return formatNumber(value, digits);
}

/** Ratios as percentages: one decimal and a non-breaking space ("76,2 %"). */
export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (!isValid(value)) {
    return "—";
  }
  return `${formatNumber(value * 100, digits)}${NBSP}%`;
}

/** Confidence interval for ratios: "IC 95 %: 0,67–0,82". */
export function formatCi(low: number, high: number, digits = 2): string {
  return `IC${NBSP}95${NBSP}%: ${formatFixed(low, digits)}–${formatFixed(high, digits)}`;
}

/** Confidence interval for values already expressed in percent points. */
export function formatCiPercent(low: number, high: number, digits = 1): string {
  return `IC${NBSP}95${NBSP}%: ${formatFixed(low * 100, digits)}–${formatFixed(high * 100, digits)}`;
}

export function formatSignedDelta(value: number | null | undefined, digits = 2): string {
  if (!isValid(value)) {
    return "—";
  }
  const rounded = Number(value.toFixed(digits));
  if (rounded === 0) {
    return "0";
  }
  return `${rounded > 0 ? "+" : "-"}${formatNumber(Math.abs(rounded), digits)}`;
}

/** Delta already expressed in percentage points ("+2,4 pp"). */
export function formatSignedPercentPoints(value: number, digits = 1): string {
  const rounded = Number(value.toFixed(digits));
  if (rounded === 0) {
    return `0,0${NBSP}pp`;
  }
  return `${rounded > 0 ? "+" : "-"}${formatFixed(Math.abs(rounded), digits)}${NBSP}pp`;
}

export function formatSignedMilliseconds(value: number, digits = 0): string {
  const rounded = Number(value.toFixed(digits));
  if (rounded === 0) {
    return "0 ms";
  }
  return `${rounded > 0 ? "+" : "-"}${formatNumber(Math.abs(rounded), digits)} ms`;
}

export function formatSignedCountDelta(value: number): string {
  const rounded = Math.round(value);
  if (rounded === 0) {
    return "0";
  }
  return `${rounded > 0 ? "+" : "-"}${String(Math.abs(rounded))}`;
}

export type DeltaTone = "success" | "danger" | "muted";

export function deltaToneFor(value: number, betterWhen: "higher" | "lower"): DeltaTone {
  if (Math.abs(value) < 0.0005) {
    return "muted";
  }
  const better = betterWhen === "higher" ? value > 0 : value < 0;
  return better ? "success" : "danger";
}

export function deltaTone(value: number): DeltaTone {
  if (value > 0.00005) {
    return "success";
  }
  if (value < -0.00005) {
    return "danger";
  }
  return "muted";
}

/** Latency: exactly one unit, never a second suffix ("420 ms", "1,2 s"). */
export function formatLatency(value: number | null | undefined): string {
  if (!isValid(value)) {
    return "—";
  }
  if (value > 0 && value < 1) {
    return "<1 ms";
  }
  if (Math.abs(value) < 1_000) {
    return `${formatNumber(Math.round(value), 0)} ms`;
  }
  return `${formatNumber(value / 1_000, 1)} s`;
}

/**
 * Trace-step durations keep sub-second detail instead of collapsing to "<1 s".
 * A zero measurement is not a duration and renders as an em dash.
 */
export function formatTraceDuration(value: number | null | undefined): string {
  if (!isValid(value) || value <= 0) {
    return "—";
  }
  if (value >= 1_000) {
    return formatDuration(value);
  }
  const digits = value >= 10 ? 1 : 2;
  return `${formatNumber(value, digits)} ms`;
}

/** Event durations: "<1 s", "12 s", "4 min 05 s", "2 h 15 min" (DESIGN §9). */
export function formatDuration(value: number | null | undefined): string {
  if (!isValid(value)) {
    return "—";
  }
  const milliseconds = Math.max(0, value);
  if (milliseconds < 1_000) {
    return "<1 s";
  }
  const totalSeconds = Math.round(milliseconds / 1_000);
  if (totalSeconds < 60) {
    return `${String(totalSeconds)} s`;
  }
  if (totalSeconds < 3_600) {
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${String(minutes)} min ${String(seconds).padStart(2, "0")} s`;
  }
  const hours = Math.floor(totalSeconds / 3_600);
  const minutes = Math.floor((totalSeconds % 3_600) / 60);
  return `${String(hours)} h ${String(minutes).padStart(2, "0")} min`;
}

/** Date and time in the clinic time zone: "1 dic 2026, 09:00" (no seconds, no a. m.). */
export function formatDate(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat(LOCALE, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: TIME_ZONE,
  }).format(date);
}

/** Time of day in the clinic time zone: "09:00". */
export function formatTime(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat(LOCALE, {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: TIME_ZONE,
  }).format(date);
}
