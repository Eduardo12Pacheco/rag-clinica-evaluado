import { describe, expect, it } from "vitest";

import {
  formatMilliseconds,
  formatMetric,
  formatPercent,
  formatSignedDelta,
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
});
