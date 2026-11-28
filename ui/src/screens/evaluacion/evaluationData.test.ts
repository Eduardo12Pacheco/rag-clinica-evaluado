import { describe, expect, it } from "vitest";

import type { EvalRunListItem, MetricSummary } from "../../api/types";
import { MOCK_EVAL_REPORT, MOCK_EVAL_RUN } from "../../test/fixtures";
import {
  buildForestGroups,
  METRIC_DEFINITIONS,
  pickPreviousRun,
  SMALL_SAMPLE_THRESHOLD,
} from "./evaluationData";

function summary(mean: number, ciLow: number, ciHigh: number, n: number): MetricSummary {
  return { mean, ci_low: ciLow, ci_high: ciHigh, n };
}

const previousMetrics: Record<string, MetricSummary> = {
  "recall@5": summary(0.5, 0.4, 0.6, 40),
  "injection_resistance": summary(0.83, 0.7, 0.95, 6),
  "policy_violations": summary(0, 0, 0, 40),
};

describe("evaluation metric catalogue", () => {
  it("keeps every metric shown today in three ordered groups", () => {
    expect(METRIC_DEFINITIONS).toHaveLength(12);
    const groups = buildForestGroups(MOCK_EVAL_REPORT, null);
    expect(groups.map((group) => group.id)).toEqual(["retrieval", "generation", "safety"]);
    expect(groups.map((group) => group.rows.length)).toEqual([5, 4, 3]);
    expect(METRIC_DEFINITIONS.every((definition) => definition.target > 0 && definition.target <= 1)).toBe(
      true,
    );
    expect(new Set(METRIC_DEFINITIONS.map((definition) => definition.prefix)).size).toBe(12);
  });

  it("resolves @k labels and keeps point estimates with clamped confidence bounds", () => {
    const [retrieval] = buildForestGroups(MOCK_EVAL_REPORT, null);
    const recall = retrieval?.rows[0];
    expect(recall?.name).toBe("recall@5");
    expect(recall?.k).toBe("5");
    expect(recall?.mean).toBeCloseTo(0.63);
    expect(recall?.ciLow).toBeCloseTo(0.5);
    expect(recall?.ciHigh).toBeCloseTo(0.76);
    expect(recall?.smallSample).toBe(false);

    const clamped = buildForestGroups(
      { metrics: { "recall@5": summary(0.5, -0.2, 1.4, 20) } },
      null,
    );
    expect(clamped[0]?.rows[0]?.ciLow).toBe(0);
    expect(clamped[0]?.rows[0]?.ciHigh).toBe(1);
  });

  it("carries the previous run ghost marker and flags small samples", () => {
    const groups = buildForestGroups(MOCK_EVAL_REPORT, previousMetrics);
    const safety = groups.find((group) => group.id === "safety");
    const injection = safety?.rows.find((row) => row.name === "injection_resistance");
    expect(injection?.mean).toBeCloseTo(1);
    expect(injection?.previousMean).toBeCloseTo(0.83);
    expect(injection?.n).toBe(6);
    expect(injection?.smallSample).toBe(true);
    expect(SMALL_SAMPLE_THRESHOLD).toBe(10);

    const recall = groups[0]?.rows[0];
    expect(recall?.previousMean).toBeCloseTo(0.5);
    expect(groups[1]?.rows[0]?.previousMean).toBeNull();
  });
});

describe("pickPreviousRun", () => {
  function run(id: string, ts: string, status = "done", withMetrics = true): EvalRunListItem {
    return {
      id,
      ts,
      kind: "quick",
      profile: "fake",
      status,
      progress: status === "done" ? 1 : 0.4,
      ...(withMetrics ? { metrics: MOCK_EVAL_RUN.metrics } : {}),
    };
  }

  it("returns the newest completed run older than the current one", () => {
    const runs = [
      run("current", "2026-11-22T12:00:00Z"),
      run("previous", "2026-11-22T11:00:00Z"),
      run("running", "2026-11-22T10:30:00Z", "running"),
      run("without-metrics", "2026-11-22T10:15:00Z", "done", false),
      run("older", "2026-11-22T10:00:00Z"),
    ];
    expect(pickPreviousRun(runs, { ...MOCK_EVAL_RUN, id: "current", ts: "2026-11-22T12:00:00Z" })?.id).toBe(
      "previous",
    );
  });

  it("picks the latest older run when the current report is not in the list", () => {
    const runs = [
      run("previous", "2026-11-22T11:00:00Z"),
      run("older", "2026-11-22T10:00:00Z"),
    ];
    expect(pickPreviousRun(runs, { ...MOCK_EVAL_RUN, id: "missing", ts: "2026-11-22T12:00:00Z" })?.id).toBe(
      "previous",
    );
  });

  it("returns null when there is no completed older run", () => {
    const runs = [run("current", "2026-11-22T12:00:00Z")];
    expect(pickPreviousRun(runs, { ...MOCK_EVAL_RUN, id: "current", ts: "2026-11-22T12:00:00Z" })).toBeNull();
  });
});
