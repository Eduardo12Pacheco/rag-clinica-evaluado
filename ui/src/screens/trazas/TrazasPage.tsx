import { Activity } from "lucide-react";
import { useEffect } from "react";
import { useNavigate, useParams } from "react-router";

import { useTrace, useTraces } from "../../api/hooks";
import { EmptyState } from "../../components/ui/EmptyState";
import { PageHeader } from "../../components/ui/PageHeader";
import { t } from "../../i18n/es-EC";
import { TraceDetail } from "./TraceDetail";
import { TraceList } from "./TraceList";

/** Trazas screen: recent runs, deep link and trace timeline (S52). */
export function TrazasPage() {
  const params = useParams();
  const navigate = useNavigate();
  const traces = useTraces();
  const selectedId = params.id ?? null;
  const trace = useTrace(selectedId ?? "");

  useEffect(() => {
    if (selectedId == null && traces.data != null && traces.data.items.length > 0) {
      const first = traces.data.items[0];
      if (first != null) {
        void navigate(`/trazas/${encodeURIComponent(first.id)}`, { replace: true });
      }
    }
  }, [navigate, selectedId, traces.data]);

  return (
    <div className="flex h-full min-h-0 flex-col" data-testid="trazas-page">
      <PageHeader title={t("trazas.title")} />
      <div className="flex min-h-0 flex-1">
        <TraceList
          traces={traces.data?.items ?? []}
          selectedId={selectedId}
          isLoading={traces.isLoading}
          error={traces.isError ? t("trazas.list.error") : null}
          onSelect={(id) => void navigate(`/trazas/${encodeURIComponent(id)}`)}
          onRetry={() => void traces.refetch()}
        />
        <main className="min-w-0 flex-1 bg-bg">
          {selectedId == null ? (
            traces.isLoading ? null : (
              <div className="flex h-full items-center justify-center p-6">
                <EmptyState
                  icon={Activity}
                  title={t("empty.title")}
                  body={
                    traces.data != null && traces.data.items.length === 0
                      ? t("trazas.list.empty")
                      : t("trazas.detail.select")
                  }
                />
              </div>
            )
          ) : (
            <TraceDetail
              trace={trace.data}
              isLoading={trace.isLoading}
              error={
                trace.isError
                  ? (trace.error as { status?: number }).status === 404
                    ? t("trazas.detail.notFound")
                    : t("trazas.detail.error")
                  : null
              }
              onRetry={() => void trace.refetch()}
            />
          )}
        </main>
      </div>
    </div>
  );
}
