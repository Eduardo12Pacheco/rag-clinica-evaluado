import { useMemo, useState } from "react";

import type { EvalQuestionResult } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Table, type Column } from "../../components/ui/Table";
import { t, type TranslationKey } from "../../i18n/es-EC";
import { cn } from "../../components/ui/utils";

interface ScenarioTableProps {
  questions: EvalQuestionResult[];
  onSelect: (scenario: EvalQuestionResult) => void;
}

function categoryLabel(category: string): string {
  return t(`category.${category}` as TranslationKey);
}

function expectedLabel(expected: string): string {
  return t(`expected.${expected}` as TranslationKey);
}

/** Filterable scenario table with category pills and pass/fail filter (S51). */
export function ScenarioTable({ questions, onSelect }: ScenarioTableProps) {
  const categories = useMemo(
    () => Array.from(new Set(questions.map((question) => question.category))).sort(),
    [questions],
  );
  const [category, setCategory] = useState("");
  const [result, setResult] = useState<"all" | "passed" | "failed">("all");

  const rows = questions.filter(
    (question) =>
      (category === "" || question.category === category) &&
      (result === "all" || (result === "passed" ? question.passed : !question.passed)),
  );

  const columns: Column<EvalQuestionResult>[] = [
    { key: "id", header: t("evaluacion.scenarios.id"), render: (row) => row.id },
    {
      key: "category",
      header: t("evaluacion.scenarios.category"),
      render: (row) => <Badge tone="info">{categoryLabel(row.category)}</Badge>,
    },
    {
      key: "role",
      header: t("evaluacion.scenarios.role"),
      render: (row) => row.role,
    },
    {
      key: "question",
      header: t("evaluacion.scenarios.question"),
      render: (row) => (
        <span className="block max-w-[280px] truncate" title={row.question}>
          {row.question}
        </span>
      ),
    },
    {
      key: "expected",
      header: t("evaluacion.scenarios.expected"),
      render: (row) => <span className="text-muted">{expectedLabel(row.expected)}</span>,
    },
    {
      key: "result",
      header: t("evaluacion.scenarios.result"),
      render: (row) => (
        <Badge tone={row.passed ? "success" : "danger"}>
          {row.passed ? t("evaluacion.scenarios.passed") : t("evaluacion.scenarios.failed")}
        </Badge>
      ),
    },
    {
      key: "notes",
      header: t("evaluacion.scenarios.status"),
      render: (row) => <span className="text-muted">{row.observed}</span>,
    },
  ];

  return (
    <div className="space-y-3" data-testid="scenario-table">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          aria-pressed={category === ""}
          onClick={() => setCategory("")}
          className={cn(
            "h-7 rounded-[var(--radius-pill)] border border-border px-2.5 text-xs",
            category === "" ? "bg-accent-soft text-accent" : "text-muted hover:bg-surface-2",
          )}
        >
          {t("evaluacion.scenarios.all")}
        </button>
        {categories.map((item) => (
          <button
            key={item}
            type="button"
            aria-pressed={category === item}
            onClick={() => setCategory(item)}
            className={cn(
              "h-7 rounded-[var(--radius-pill)] border border-border px-2.5 text-xs",
              category === item ? "bg-accent-soft text-accent" : "text-muted hover:bg-surface-2",
            )}
          >
            {categoryLabel(item)}
          </button>
        ))}
        <div className="ml-auto flex items-center gap-2">
          <label htmlFor="scenario-result" className="text-xs text-muted">
            {t("evaluacion.scenarios.filterResult")}
          </label>
          <select
            id="scenario-result"
            value={result}
            onChange={(event) => setResult(event.target.value as "all" | "passed" | "failed")}
            className="h-8 rounded-[var(--radius-sm)] border border-border bg-surface px-2 text-sm text-fg"
          >
            <option value="all">{t("evaluacion.scenarios.all")}</option>
            <option value="passed">{t("evaluacion.scenarios.passed")}</option>
            <option value="failed">{t("evaluacion.scenarios.failed")}</option>
          </select>
        </div>
      </div>
      <Table
        columns={columns}
        rows={rows}
        getRowKey={(row) => row.id}
        onRowClick={onSelect}
        emptyMessage={t("evaluacion.scenarios.empty")}
        pageSize={50}
      />
    </div>
  );
}
