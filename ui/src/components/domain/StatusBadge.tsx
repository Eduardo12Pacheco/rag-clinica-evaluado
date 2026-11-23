import { t, type TranslationKey } from "../../i18n/es-EC";
import { Badge, type BadgeTone } from "../ui/Badge";

interface StatusStyle {
  tone: BadgeTone;
  labelKey: TranslationKey;
}

const STATUS_STYLES: Record<string, StatusStyle> = {
  active: { tone: "success", labelKey: "badge.status.active" },
  running: { tone: "warning", labelKey: "badge.status.running" },
  done: { tone: "success", labelKey: "badge.status.done" },
  failed: { tone: "danger", labelKey: "badge.status.failed" },
  quarantined: { tone: "warning", labelKey: "badge.status.quarantined" },
  deleted: { tone: "neutral", labelKey: "badge.status.deleted" },
  scheduled: { tone: "info", labelKey: "badge.status.scheduled" },
  completed: { tone: "success", labelKey: "badge.status.completed" },
  cancelled: { tone: "neutral", labelKey: "badge.status.cancelled" },
  no_show: { tone: "danger", labelKey: "badge.status.no_show" },
  answered: { tone: "success", labelKey: "badge.status.answered" },
  abstained: { tone: "warning", labelKey: "badge.status.abstained" },
  out_of_domain: { tone: "neutral", labelKey: "badge.status.out_of_domain" },
  blocked_medical: { tone: "danger", labelKey: "badge.status.blocked" },
  blocked_emergency: { tone: "danger", labelKey: "badge.status.blocked" },
  blocked_injection: { tone: "danger", labelKey: "badge.status.blocked" },
  error: { tone: "danger", labelKey: "badge.status.blocked" },
  bot: { tone: "accent", labelKey: "badge.conversation.bot" },
  human: { tone: "info", labelKey: "badge.conversation.human" },
  pending_approval: { tone: "warning", labelKey: "badge.conversation.pending_approval" },
  locked: { tone: "danger", labelKey: "badge.conversation.locked" },
  closed: { tone: "neutral", labelKey: "badge.conversation.closed" },
};

interface StatusBadgeProps {
  status: string;
  className?: string;
}

/** Textual status badge; colour is never the only carrier (DESIGN §6.8). */
export function StatusBadge({ status, className }: StatusBadgeProps) {
  const style = STATUS_STYLES[status];
  if (!style) {
    return <Badge className={className}>{status}</Badge>;
  }
  return (
    <Badge tone={style.tone} className={className}>
      {t(style.labelKey)}
    </Badge>
  );
}
