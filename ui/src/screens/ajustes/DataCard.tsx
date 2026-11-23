import { Database } from "lucide-react";

import { useIndexEmbed, useReady, useSession } from "../../api/hooks";
import type { SettingsPayload } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";

interface DataCardProps {
  settings: SettingsPayload;
}

/** Data card: data directory, index counts, vector reindex and seed hint (S52). */
export function DataCard({ settings }: DataCardProps) {
  const session = useSession();
  const ready = useReady();
  const embed = useIndexEmbed();
  const { show } = useToast();
  const isAdmin = session.data?.role === "admin";

  function reindex() {
    embed.mutate(undefined, {
      onSuccess: () => show(t("ajustes.data.reindexStarted"), "success"),
      onError: () => show(t("ajustes.data.reindexError"), "danger"),
    });
  }

  return (
    <Card
      title={t("ajustes.data.title")}
      action={
        isAdmin ? (
          <Button variant="secondary" size="sm" onClick={reindex} isLoading={embed.isPending}>
            {t("ajustes.data.reindex")}
          </Button>
        ) : null
      }
    >
      <div className="space-y-3">
        <div>
          <span className="block text-[13px] font-medium text-muted">{t("ajustes.data.home")}</span>
          <code className="mt-1 block break-all rounded-[var(--radius-sm)] bg-surface-2 px-2 py-1.5 font-mono text-[13px] text-fg">
            {settings.values.home ?? "—"}
          </code>
        </div>
        <dl className="grid grid-cols-2 gap-3">
          <div className="rounded-[var(--radius-sm)] border border-border p-3">
            <dt className="text-xs text-muted">{t("ajustes.data.documents")}</dt>
            <dd className="mt-0.5 text-[22px] font-semibold tabular-nums text-fg">
              {ready.data?.documents ?? "—"}
            </dd>
          </div>
          <div className="rounded-[var(--radius-sm)] border border-border p-3">
            <dt className="text-xs text-muted">{t("ajustes.data.chunks")}</dt>
            <dd className="mt-0.5 text-[22px] font-semibold tabular-nums text-fg">
              {ready.data?.chunks ?? "—"}
            </dd>
          </div>
        </dl>
        <p className="flex items-start gap-2 text-xs text-subtle">
          <Database size={14} aria-hidden="true" className="mt-0.5 shrink-0" />
          {t("ajustes.data.seedHint")}
        </p>
      </div>
    </Card>
  );
}
