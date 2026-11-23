import { ShieldAlert, ShieldCheck } from "lucide-react";

import type { ChainStatus } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { t } from "../../i18n/es-EC";

interface ChainStatusCardProps {
  chain: ChainStatus | undefined;
  isVerifying: boolean;
  canVerify: boolean;
  onVerify: () => void;
}

/** Audit chain status card with the admin "verify now" action (S53). */
export function ChainStatusCard({
  chain,
  isVerifying,
  canVerify,
  onVerify,
}: ChainStatusCardProps) {
  const ok = chain?.ok ?? true;
  return (
    <Card
      className={ok ? "border-success-soft" : "border-danger-soft"}
      bodyClassName="flex flex-wrap items-center justify-between gap-3 p-4"
    >
      <div className="flex items-start gap-3" data-testid="chain-status">
        <span
          className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${
            ok ? "bg-success-soft text-success-fg" : "bg-danger-soft text-danger-fg"
          }`}
        >
          {ok ? (
            <ShieldCheck size={20} aria-hidden="true" />
          ) : (
            <ShieldAlert size={20} aria-hidden="true" />
          )}
        </span>
        <div>
          <p className="text-sm font-medium text-fg">
            {ok
              ? t("auditoria.chain.ok", { count: chain?.events ?? 0 })
              : t("auditoria.chain.broken", { seq: chain?.first_bad_seq ?? "?" })}
          </p>
          <p className="mt-1">
            <Badge tone={ok ? "success" : "danger"}>
              {ok ? t("badge.status.completed") : t("badge.status.failed")}
            </Badge>
          </p>
        </div>
      </div>
      {canVerify ? (
        <Button variant="ghost" isLoading={isVerifying} onClick={onVerify}>
          {t("auditoria.chain.verify")}
        </Button>
      ) : null}
    </Card>
  );
}
