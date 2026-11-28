import { describe, expect, it } from "vitest";

import {
  deltaToneFor,
  formatCi,
  formatCiPercent,
  formatDate,
  formatDuration,
  formatInteger,
  formatLatency,
  formatMetric,
  formatPercent,
  formatSignedCountDelta,
  formatSignedDelta,
  formatSignedMilliseconds,
  formatSignedPercentPoints,
  formatTraceDuration,
  formatTime,
  NBSP,
} from "./format";

describe("shared es-EC formats (DESIGN §10)", () => {
  it("writes decimals with a comma and at most two digits", () => {
    expect(formatMetric(0.749636)).toBe("0,75");
    expect(formatMetric(0.5)).toBe("0,5");
    expect(formatMetric(0.1447, 2)).toBe("0,14");
    expect(formatMetric(undefined)).toBe("—");
    expect(formatMetric(Number.NaN)).toBe("—");
  });

  it("writes percentages with one decimal and a non-breaking space", () => {
    expect(formatPercent(0.762)).toBe(`76,2${NBSP}%`);
    expect(formatPercent(0.54)).toBe(`54${NBSP}%`);
    expect(formatPercent(1)).toBe(`100${NBSP}%`);
    expect(formatPercent(0)).toBe(`0${NBSP}%`);
    expect(formatPercent(undefined)).toBe("—");
  });

  it("writes confidence intervals exactly as specified", () => {
    expect(formatCi(0.6725, 0.817)).toBe(`IC${NBSP}95${NBSP}%: 0,67–0,82`);
    expect(formatCiPercent(0.725, 0.812)).toBe(`IC${NBSP}95${NBSP}%: 72,5–81,2`);
  });

  it("formats signed deltas, points and milliseconds with a comma", () => {
    expect(formatSignedDelta(0.1447)).toBe("+0,14");
    expect(formatSignedDelta(-0.1447)).toBe("-0,14");
    expect(formatSignedDelta(-0.0001)).toBe("0");
    expect(formatSignedPercentPoints(2.42)).toBe(`+2,4${NBSP}pp`);
    expect(formatSignedPercentPoints(-0.04)).toBe(`0,0${NBSP}pp`);
    expect(formatSignedMilliseconds(-12.4)).toBe("-12 ms");
    expect(formatSignedMilliseconds(0.2)).toBe("0 ms");
    expect(formatSignedCountDelta(1)).toBe("+1");
    expect(formatSignedCountDelta(-2)).toBe("-2");
    expect(formatSignedCountDelta(0)).toBe("0");
  });

  it("tones deltas according to whether higher or lower is better", () => {
    expect(deltaToneFor(0.02, "higher")).toBe("success");
    expect(deltaToneFor(0.02, "lower")).toBe("danger");
    expect(deltaToneFor(-0.02, "lower")).toBe("success");
    expect(deltaToneFor(0, "higher")).toBe("muted");
  });

  it("formats latencies with exactly one unit", () => {
    expect(formatLatency(42.24)).toBe("42 ms");
    expect(formatLatency(420)).toBe("420 ms");
    expect(formatLatency(1_200)).toBe("1,2 s");
    expect(formatLatency(14_467.5)).toBe("14,5 s");
    expect(formatLatency(0.42)).toBe("<1 ms");
    expect(formatLatency(undefined)).toBe("—");
  });

  it("formats trace durations in milliseconds without losing sub-second detail", () => {
    expect(formatTraceDuration(0)).toBe("—");
    expect(formatTraceDuration(0.039)).toBe("0,04 ms");
    expect(formatTraceDuration(10.43)).toBe("10,4 ms");
    expect(formatTraceDuration(56.7)).toBe("56,7 ms");
    expect(formatTraceDuration(1_500)).toBe("2 s");
    expect(formatTraceDuration(undefined)).toBe("—");
  });

  it("formats event durations with the DESIGN §9 unit ladder", () => {
    expect(formatDuration(120)).toBe("<1 s");
    expect(formatDuration(12_000)).toBe("12 s");
    expect(formatDuration(245_000)).toBe("4 min 05 s");
    expect(formatDuration(8_100_000)).toBe("2 h 15 min");
    expect(formatDuration(undefined)).toBe("—");
  });

  it("formats clinic dates and times without seconds or a. m.", () => {
    expect(formatDate("2026-12-01T14:00:00Z")).toBe("1 dic 2026, 09:00");
    expect(formatDate("2026-11-22T07:05:00-05:00")).toBe("22 nov 2026, 07:05");
    expect(formatTime("2026-12-01T14:00:00Z")).toBe("09:00");
    expect(formatDate("not-a-date")).toBe("not-a-date");
    expect(formatDate(null)).toBe("—");
  });

  it("groups integers with the es-EC separator", () => {
    expect(formatInteger(1234)).toBe("1.234");
    expect(formatInteger(0)).toBe("0");
    expect(formatInteger(undefined)).toBe("—");
  });
});
