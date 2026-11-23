import type { ReactNode } from "react";

import { cn } from "./utils";

interface PaneProps {
  title: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}

/** Pane with a 56 px header whose content scrolls internally (DESIGN §6.4). */
export function Pane({ title, actions, children, className, bodyClassName }: PaneProps) {
  return (
    <section className={cn("flex min-h-0 flex-col bg-surface", className)}>
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border px-4">
        <h2 className="truncate text-[18px] font-semibold text-fg">{title}</h2>
        {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
      </header>
      <div className={cn("min-h-0 flex-1 overflow-y-auto p-4", bodyClassName)}>{children}</div>
    </section>
  );
}
