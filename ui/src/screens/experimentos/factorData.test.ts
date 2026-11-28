import { describe, expect, it } from "vitest";

import { MOCK_EXPERIMENT_RESULT } from "../../test/fixtures";
import { factorAxisDomain, factorChartData } from "./factorData";

describe("factorChartData", () => {
  it("plots mean nDCG per chunking level at the reference depth with a 95% CI", () => {
    const points = factorChartData(MOCK_EXPERIMENT_RESULT, "chunking");
    expect(points.map((point) => point.level)).toEqual(["fixed_400_80", "markdown_600"]);
    expect(points[0]?.value).toBeCloseTo(0.525, 6);
    expect(points[0]?.n).toBe(2);
    expect(points[0]?.ciLow).toBeCloseTo(0.448774, 5);
    expect(points[0]?.ciHigh).toBeCloseTo(0.601226, 5);
    expect(points[1]?.value).toBeCloseTo(0.685, 6);
  });

  it("averages retrieval buckets independently of the stale factor_effects map", () => {
    const points = factorChartData(MOCK_EXPERIMENT_RESULT, "retrieval");
    const byLevel = Object.fromEntries(points.map((point) => [point.level, point]));
    expect(byLevel.bm25?.value).toBeCloseTo(0.66, 6);
    expect(byLevel.hybrid?.value).toBeCloseTo(0.55, 6);
    expect(points.every((point) => point.ciLow <= point.value && point.value <= point.ciHigh)).toBe(
      true,
    );
  });

  it("uses every depth for the k factor", () => {
    const points = factorChartData(MOCK_EXPERIMENT_RESULT, "k");
    expect(points).toHaveLength(1);
    expect(points[0]?.level).toBe("5");
    expect(points[0]?.value).toBeCloseTo(0.605, 6);
    expect(points[0]?.n).toBe(4);
  });

  it("collapses a single observation to a zero-width interval", () => {
    const single = { ...MOCK_EXPERIMENT_RESULT, runs: [MOCK_EXPERIMENT_RESULT.runs[0]!] };
    const points = factorChartData(single, "rerank");
    expect(points).toHaveLength(1);
    expect(points[0]?.level).toBe("0");
    expect(points[0]?.ciLow).toBeCloseTo(points[0]?.value ?? 0, 6);
    expect(points[0]?.ciHigh).toBeCloseTo(points[0]?.value ?? 0, 6);
  });
});

describe("factorAxisDomain", () => {
  const point = (value: number, ciLow: number, ciHigh: number) => ({
    level: "x",
    value,
    ciLow,
    ciHigh,
    n: 2,
  });

  it("keeps a metric scale anchored at zero", () => {
    expect(factorAxisDomain([point(0.68, 0.6, 0.75)])).toEqual([0, 1]);
  });

  it("uses a zero-centered diverging axis when the factor values are deltas", () => {
    expect(factorAxisDomain([point(0.12, 0.02, 0.15), point(-0.08, -0.15, 0.01)])).toEqual([
      -0.2, 0.2,
    ]);
  });
});
