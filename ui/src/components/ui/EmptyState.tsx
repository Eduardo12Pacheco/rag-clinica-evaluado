import type { LucideIcon } from "lucide-react";
import { Inbox } from "lucide-react";
import type { ReactNode } from "react";

import { t } from "../../i18n/es-EC";

interface EmptyStateProps {
  icon?: LucideIcon;
  title?: string;
  body?: string;
  action?: ReactNode;
}

/** Centred empty state: 48 px muted icon, one sentence, one action (DESIGN §4). */
export function EmptyState({ icon: Icon = Inbox, title, body, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 px-6 py-10 text-center">
      <Icon aria-hidden="true" size={48} className="text-subtle" strokeWidth={1.5} />
      <div className="space-y-1">
        <p className="text-sm font-medium text-fg">{title ?? t("empty.title")}</p>
        <p className="text-sm text-muted">{body ?? t("empty.body")}</p>
      </div>
      {action}
    </div>
  );
}
