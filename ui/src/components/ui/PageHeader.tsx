import type { ReactNode } from "react";

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}

/** 56 px page header: title left, page-level actions top-right (DESIGN §6.2). */
export function PageHeader({ title, subtitle, actions }: PageHeaderProps) {
  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-border bg-bg px-6">
      <div className="min-w-0">
        <h1 className="truncate text-[22px] font-semibold leading-[30px] text-fg">{title}</h1>
        {subtitle ? <p className="truncate text-sm text-muted">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
    </header>
  );
}
