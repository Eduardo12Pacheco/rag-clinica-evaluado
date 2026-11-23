import type { ReactNode } from "react";

import { Card } from "../ui/Card";
import { cn } from "../ui/utils";

interface StatCardProps {
  label: string;
  value: string;
  hint?: string;
  action?: ReactNode;
  emphasis?: "default" | "success" | "warning" | "danger";
  className?: string;
}

const emphasisClass: Record<NonNullable<StatCardProps["emphasis"]>, string> = {
  default: "text-fg",
  success: "text-success-fg",
  warning: "text-warning-fg",
  danger: "text-danger-fg",
};

/** Compact KPI tile used by experiment and evaluation screens (DESIGN §5.6). */
export function StatCard({ label, value, hint, action, emphasis = "default", className }: StatCardProps) {
  return (
    <Card className={cn("min-w-0", className)} bodyClassName="p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-[0.04em] text-muted">{label}</p>
        {action}
      </div>
      <p className={cn("mt-2 text-[22px] font-semibold leading-[30px] tabular-nums", emphasisClass[emphasis])}>
        {value}
      </p>
      {hint ? <p className="mt-1 text-xs text-subtle">{hint}</p> : null}
    </Card>
  );
}
