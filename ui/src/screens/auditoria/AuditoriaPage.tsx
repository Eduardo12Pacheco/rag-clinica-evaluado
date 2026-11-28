import { Download } from "lucide-react";
import { useState } from "react";

import { useAudit, useSession, useVerifyAudit } from "../../api/hooks";
import { API_BASE } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Input } from "../../components/ui/Input";
import { PageHeader } from "../../components/ui/PageHeader";
import { ShortId } from "../../components/ui/ShortId";
import { Table, type Column } from "../../components/ui/Table";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { actorLabel, auditEventLabel } from "../../lib/labels";
import { formatRunDate } from "../formatMetrics";
import { ChainStatusCard } from "./ChainStatusCard";

interface AuditRow {
  seq: number;
  ts: string;
  actor: string;
  event: string;
  subject: string | null;
  hash: string;
}

/** Auditoria screen: chain status, filters, table and CSV export (S53). */
export function AuditoriaPage() {
  const session = useSession();
  const { show } = useToast();
  const [actor, setActor] = useState("");
  const [event, setEvent] = useState("");
  const [since, setSince] = useState("");
  const [until, setUntil] = useState("");
  const filters = {
    actor: actor.trim() === "" ? undefined : actor.trim(),
    event: event.trim() === "" ? undefined : event.trim(),
    since: since === "" ? undefined : since,
    until: until === "" ? undefined : until,
  };
  const audit = useAudit(filters);
  const verify = useVerifyAudit();
  const isAdmin = session.data?.role === "admin";

  function verifyNow() {
    verify.mutate(undefined, {
      onSuccess: (result) => {
        show(
          result.ok ? t("auditoria.chain.verified") : t("auditoria.chain.diverged"),
          result.ok ? "success" : "danger",
        );
      },
      onError: () => show(t("auditoria.error"), "danger"),
    });
  }

  const columns: Column<AuditRow>[] = [
    {
      key: "time",
      header: t("auditoria.table.time"),
      render: (row) => <span className="whitespace-nowrap text-muted">{formatRunDate(row.ts)}</span>,
    },
    {
      key: "actor",
      header: t("auditoria.table.actor"),
      render: (row) => (
        <span className="flex min-w-0 items-baseline gap-1.5">
          <span>{actorLabel(row.actor)}</span>
          <span className="font-mono text-[11px] text-subtle">{row.actor}</span>
        </span>
      ),
    },
    {
      key: "event",
      header: t("auditoria.table.event"),
      render: (row) => (
        <span className="flex min-w-0 items-baseline gap-1.5">
          <span className="truncate">{auditEventLabel(row.event)}</span>
          <span className="font-mono text-[11px] text-subtle">{row.event}</span>
        </span>
      ),
    },
    {
      key: "subject",
      header: t("auditoria.table.subject"),
      render: (row) => <span className="truncate">{row.subject ?? "—"}</span>,
    },
    {
      key: "hash",
      header: t("auditoria.table.hash"),
      render: (row) => (
        <ShortId
          value={row.hash}
          label={t("auditoria.table.copyHash", { seq: row.seq })}
        />
      ),
    },
  ];

  return (
    <div className="flex min-h-full flex-col" data-testid="auditoria-page">
      <PageHeader
        title={t("auditoria.title")}
        actions={
          isAdmin ? (
            <Button
              variant="secondary"
              icon={<Download size={16} aria-hidden="true" />}
              onClick={() => window.location.assign(`${API_BASE}/audit/export.csv`)}
            >
              {t("auditoria.export")}
            </Button>
          ) : null
        }
      />
      <div className="space-y-4 p-6">
        <ChainStatusCard
          chain={audit.data?.chain}
          isVerifying={verify.isPending}
          canVerify={isAdmin}
          onVerify={verifyNow}
        />

        <Card bodyClassName="p-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-44">
              <label htmlFor="audit-actor" className="mb-1.5 block text-[13px] font-medium text-muted">
                {t("auditoria.filters.actor")}
              </label>
              <Input id="audit-actor" value={actor} onChange={(event) => setActor(event.target.value)} />
            </div>
            <div className="w-52">
              <label htmlFor="audit-event" className="mb-1.5 block text-[13px] font-medium text-muted">
                {t("auditoria.filters.event")}
              </label>
              <Input id="audit-event" value={event} onChange={(event) => setEvent(event.target.value)} />
            </div>
            <div className="w-40">
              <label htmlFor="audit-since" className="mb-1.5 block text-[13px] font-medium text-muted">
                {t("auditoria.filters.since")}
              </label>
              <Input
                id="audit-since"
                type="date"
                value={since}
                onChange={(event) => setSince(event.target.value)}
              />
            </div>
            <div className="w-40">
              <label htmlFor="audit-until" className="mb-1.5 block text-[13px] font-medium text-muted">
                {t("auditoria.filters.until")}
              </label>
              <Input
                id="audit-until"
                type="date"
                value={until}
                onChange={(event) => setUntil(event.target.value)}
              />
            </div>
            <Button
              variant="ghost"
              onClick={() => {
                setActor("");
                setEvent("");
                setSince("");
                setUntil("");
              }}
            >
              {t("auditoria.filters.clear")}
            </Button>
          </div>
        </Card>

        <div data-testid="audit-table">
          <Table
            columns={columns}
            rows={audit.data?.items ?? []}
            getRowKey={(row) => String(row.seq)}
            isLoading={audit.isLoading}
            error={audit.isError ? t("auditoria.error") : null}
            onRetry={() => void audit.refetch()}
            emptyMessage={t("auditoria.empty")}
            caption={`${t("auditoria.title")} · ${audit.data?.total ?? 0}`}
            pageSize={50}
          />
        </div>
      </div>
    </div>
  );
}
