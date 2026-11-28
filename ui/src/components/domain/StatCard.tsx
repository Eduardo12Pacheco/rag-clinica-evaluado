import type { ReactNode } from "react";

import { Card } from "../ui/Card";
import { cn } from "../ui/utils";

interface StatCardProps {
  label: string;
  value: string;
  hint?: ReactNode;
  action?: ReactNode;
  emphasis?: "default" | "success" | "warning" | "danger";
  className?: string;
  labelClassName?: string;
  dense?: boolean;
  volatile?: boolean;
}

const emphasisClass: Record<NonNullable<StatCardProps["emphasis"]>, string> = {
  default: "text-fg",
  success: "text-success-fg",
  warning: "text-warning-fg",
  danger: "text-danger-fg",
};

/** Compact KPI tile used by experiment and evaluation screens (DESIGN §5.6). */
export function StatCard({
  label,
  value,
  hint,
  action,
  emphasis = "default",
  className,
  labelClassName,
  dense = false,
  volatile = false,
}: StatCardProps) {
  return (
    <Card className={cn("min-w-0", className)} bodyClassName="p-4">
      <div className="flex items-start justify-between gap-2">
        <p
          className={cn(
            "text-xs font-medium uppercase tracking-[0.04em] text-muted",
            labelClassName,
          )}
        >
          {label}
        </p>
        {action}
      </div>
      <p
        data-volatile={volatile ? true : undefined}
        className={cn(
          "font-semibold tabular-nums",
          dense ? "mt-1.5 text-[20px] leading-[26px]" : "mt-2 text-[22px] leading-[30px]",
          emphasisClass[emphasis],
        )}
      >
        {value}
      </p>
      {hint ? (
        <div
          data-volatile={volatile ? true : undefined}
          className={cn("text-xs text-subtle", dense ? "mt-0.5" : "mt-1")}
        >
          {hint}
        </div>
      ) : null}
    </Card>
  );
}
