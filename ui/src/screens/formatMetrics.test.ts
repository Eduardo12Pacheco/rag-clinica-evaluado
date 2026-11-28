import { describe, expect, it } from "vitest";

import {
  deltaToneFor,
  formatMilliseconds,
  formatMetric,
  formatPercent,
  formatSignedCountDelta,
  formatSignedDelta,
  formatSignedMilliseconds,
  formatSignedPercentPoints,
} from "./formatMetrics";

describe("formatMetrics", () => {
  it("formats a metric with a fixed number of decimals and a dash for missing values", () => {
    expect(formatMetric(0.749636)).toBe("0.7496");
    expect(formatMetric(0.749636, 2)).toBe("0.75");
    expect(formatMetric(undefined)).toBe("—");
    expect(formatMetric(Number.NaN)).toBe("—");
  });

  it("formats latencies with exactly one unit", () => {
    expect(formatMilliseconds(42.2, 0)).toBe("42 ms");
    expect(formatMilliseconds(42.24)).toBe("42.2 ms");
    expect(formatMilliseconds(14467.5, 0)).toBe("14468 ms");
    expect(formatMilliseconds(undefined)).toBe("—");
  });

  it("formats rates, percentages and signed deltas", () => {
    expect(formatPercent(0.54)).toBe("54.0%");
    expect(formatPercent(undefined)).toBe("—");
    expect(formatSignedDelta(0.0212)).toBe("+0.0212");
    expect(formatSignedDelta(-0.0002)).toBe("-0.0002");
  });

  it("formats previous-run deltas with a single unit", () => {
    expect(formatSignedPercentPoints(2.42)).toBe("+2.4 pp");
    expect(formatSignedPercentPoints(-0.04)).toBe("0.0 pp");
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
});
