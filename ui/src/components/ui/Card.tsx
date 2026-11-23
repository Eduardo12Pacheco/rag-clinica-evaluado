import type { ReactNode } from "react";

import { cn } from "./utils";

interface CardProps {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}

/** Surface card: header title left, at most one action right (DESIGN §4). */
export function Card({ title, action, children, className, bodyClassName }: CardProps) {
  return (
    <section
      className={cn(
        "rounded-[var(--radius-md)] border border-border bg-surface shadow-[var(--shadow-1)]",
        className,
      )}
    >
      {(title || action) && (
        <header className="flex min-h-14 items-center justify-between gap-3 border-b border-border px-4 py-2">
          {title ? <h3 className="text-[15px] font-semibold text-fg">{title}</h3> : <span />}
          {action}
        </header>
      )}
      <div className={cn("p-4", bodyClassName)}>{children}</div>
    </section>
  );
}
