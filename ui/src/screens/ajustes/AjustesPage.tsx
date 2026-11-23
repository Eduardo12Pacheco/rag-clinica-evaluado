import { useModelStatus, useSession, useSettings } from "../../api/hooks";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { PageHeader } from "../../components/ui/PageHeader";
import { Skeleton } from "../../components/ui/Skeleton";
import { t } from "../../i18n/es-EC";
import { AboutCard } from "./AboutCard";
import { AccessCard } from "./AccessCard";
import { DataCard } from "./DataCard";
import { ModelCard } from "./ModelCard";
import { PoliciesCard } from "./PoliciesCard";
import { RetrievalCard } from "./RetrievalCard";

function LoadingGrid() {
  return (
    <div className="grid gap-4 p-6 xl:grid-cols-2" data-testid="ajustes-loading">
      {Array.from({ length: 6 }, (_, index) => (
        <div key={index} className="rounded-[var(--radius-md)] border border-border bg-surface p-4">
          <Skeleton className="h-5 w-40" />
          <Skeleton className="mt-4 h-9 w-full" />
          <Skeleton className="mt-3 h-9 w-3/4" />
          <Skeleton className="mt-3 h-9 w-1/2" />
        </div>
      ))}
    </div>
  );
}

/** Ajustes screen: model, retrieval, access, policies, data and about (S52, T19). */
export function AjustesPage() {
  const settings = useSettings();
  const models = useModelStatus();
  const session = useSession();
  const isAdmin = session.data?.role === "admin";

  return (
    <div className="flex min-h-full flex-col" data-testid="ajustes-page">
      <PageHeader title={t("ajustes.title")} />
      {settings.isLoading ? (
        <LoadingGrid />
      ) : settings.isError || settings.data == null ? (
        <div className="p-6">
          <ErrorBanner message={t("ajustes.error")} onRetry={() => void settings.refetch()} />
        </div>
      ) : (
        <div className="grid gap-4 p-6 xl:grid-cols-2">
          <ModelCard settings={settings.data} models={models.data} isAdmin={isAdmin} />
          <RetrievalCard settings={settings.data} isAdmin={isAdmin} />
          <AccessCard />
          <PoliciesCard />
          <DataCard settings={settings.data} />
          <AboutCard />
        </div>
      )}
    </div>
  );
}
