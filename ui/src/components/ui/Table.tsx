import { useState, type ReactNode } from "react";

import { t } from "../../i18n/es-EC";
import { ErrorBanner } from "./ErrorBanner";
import { Skeleton } from "./Skeleton";
import { cn } from "./utils";

export interface Column<T> {
  key: string;
  header: ReactNode;
  render: (row: T) => ReactNode;
  align?: "left" | "right";
  className?: string;
}

interface TableProps<T> {
  columns: Column<T>[];
  rows: T[];
  getRowKey: (row: T) => string;
  caption?: string;
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  emptyMessage?: string;
  onRowClick?: (row: T) => void;
  rowClassName?: (row: T) => string | undefined;
  pageSize?: number;
  dense?: boolean;
}

/** Data table with sticky caption header, 44 px rows and in-frame states. */
export function Table<T>({
  columns,
  rows,
  getRowKey,
  caption,
  isLoading = false,
  error = null,
  onRetry,
  emptyMessage,
  onRowClick,
  rowClassName,
  pageSize = 50,
  dense = false,
}: TableProps<T>) {
  const [page, setPage] = useState(0);
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  const currentPage = Math.min(page, pages - 1);
  const visible = rows.slice(currentPage * pageSize, currentPage * pageSize + pageSize);

  return (
    <div className="rounded-[var(--radius-md)] border border-border bg-surface">
      <div
        role="region"
        aria-label={caption ?? t("common.tableRegion")}
        tabIndex={0}
        className="max-h-[560px] overflow-auto [scrollbar-gutter:stable]"
      >
        <table className="w-full border-collapse text-left text-sm">
          {caption ? (
            <caption className="sticky top-0 z-10 bg-surface px-4 py-2 text-left text-xs font-medium uppercase tracking-[0.04em] text-muted">
              {caption}
            </caption>
          ) : null}
          <thead>
            <tr className="border-b border-border">
              {columns.map((column) => (
                <th
                  key={column.key}
                  scope="col"
                  className={cn(
                    "bg-surface py-2 text-xs font-medium uppercase tracking-[0.04em] text-muted",
                    dense ? "px-2" : "px-4",
                    column.align === "right" ? "text-right" : "text-left",
                    column.className,
                  )}
                >
                  {column.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading
              ? Array.from({ length: 4 }, (_, index) => (
                  <tr key={`skeleton-${index}`} data-testid="table-loading" className="h-11">
                    {columns.map((column) => (
                      <td key={column.key} className="px-4 py-2">
                        <Skeleton className="h-3 w-full max-w-[160px]" />
                      </td>
                    ))}
                  </tr>
                ))
              : visible.map((row, index) => (
                  <tr
                    key={getRowKey(row)}
                    data-state={rowClassName?.(row)}
                    tabIndex={onRowClick ? 0 : undefined}
                    className={cn(
                      "h-11 border-b border-border last:border-b-0",
                      onRowClick && "cursor-pointer hover:bg-surface-2",
                      rowClassName?.(row),
                    )}
                    onClick={onRowClick ? () => onRowClick(row) : undefined}
                    onKeyDown={(event) => {
                      if (onRowClick == null) {
                        return;
                      }
                      if (event.key === "Enter") {
                        onRowClick(row);
                        return;
                      }
                      if (event.key !== "j" && event.key !== "k") {
                        return;
                      }
                      event.preventDefault();
                      const siblings = event.currentTarget.parentElement?.children;
                      const target = siblings?.item(index + (event.key === "j" ? 1 : -1));
                      if (target instanceof HTMLElement) {
                        target.focus();
                      }
                    }}
                  >
                    {columns.map((column) => (
                      <td
                        key={column.key}
                        className={cn(
                          "py-2 text-fg",
                          dense ? "px-2" : "px-4",
                          column.align === "right" && "text-right tabular-nums",
                          column.className,
                        )}
                      >
                        {column.render(row)}
                      </td>
                    ))}
                  </tr>
                ))}
          </tbody>
        </table>
        {!isLoading && error ? (
          <div data-testid="table-error" className="p-4">
            <ErrorBanner message={error} onRetry={onRetry} />
          </div>
        ) : null}
        {!isLoading && !error && rows.length === 0 ? (
          <p data-testid="table-empty" className="p-8 text-center text-sm text-muted">
            {emptyMessage ?? t("table.empty")}
          </p>
        ) : null}
      </div>
      {!isLoading && !error && rows.length > pageSize ? (
        <div className="flex items-center justify-between border-t border-border px-4 py-2 text-xs text-muted">
          <span>{t("common.page", { page: currentPage + 1, pages })}</span>
          <div className="flex gap-2">
            <button
              type="button"
              className="rounded px-2 py-1 hover:bg-surface-2 disabled:opacity-40"
              onClick={() => setPage((value) => Math.max(0, value - 1))}
              disabled={currentPage === 0}
            >
              {t("common.previous")}
            </button>
            <button
              type="button"
              className="rounded px-2 py-1 hover:bg-surface-2 disabled:opacity-40"
              onClick={() => setPage((value) => Math.min(pages - 1, value + 1))}
              disabled={currentPage >= pages - 1}
            >
              {t("common.next")}
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
