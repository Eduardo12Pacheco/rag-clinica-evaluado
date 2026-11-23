import { MessageSquare } from "lucide-react";
import { Link, Navigate, Outlet, Route, Routes, useLocation } from "react-router";

import { useSession } from "./api/hooks";
import { AppShell } from "./components/layout/AppShell";
import { buttonVariants } from "./components/ui/Button";
import { EmptyState } from "./components/ui/EmptyState";
import { PageHeader } from "./components/ui/PageHeader";
import { Skeleton } from "./components/ui/Skeleton";
import { t, type TranslationKey } from "./i18n/es-EC";
import { DocumentosPage } from "./screens/documentos/DocumentosPage";
import { DocumentViewerPage } from "./screens/documentos/DocumentViewerPage";
import { LoginPage } from "./screens/login/LoginPage";
import { PlaygroundPage } from "./screens/playground/PlaygroundPage";

/** Redirect anonymous visitors to /login while the session query resolves. */
function RequireAuth() {
  const location = useLocation();
  const session = useSession();
  if (session.isLoading) {
    return (
      <div className="flex h-full flex-col gap-3 p-6" data-testid="session-loading">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-full w-full" />
      </div>
    );
  }
  if (session.data == null) {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />;
  }
  return <Outlet />;
}

function SectionPlaceholder({ titleKey, body }: { titleKey: TranslationKey; body?: string }) {
  return (
    <div className="flex min-h-full flex-col">
      <PageHeader title={t(titleKey)} />
      <div className="flex flex-1 items-center justify-center">
        <EmptyState icon={MessageSquare} body={body ?? t("empty.body")} />
      </div>
    </div>
  );
}

function NotFoundPage() {
  return (
    <div className="flex min-h-full flex-col bg-bg">
      <main className="flex flex-1 items-center justify-center px-4">
        <EmptyState
          title={t("notFound.title")}
          body={t("notFound.body")}
          action={
            <Link to="/" className={buttonVariants({ variant: "primary" })}>
              {t("notFound.action")}
            </Link>
          }
        />
      </main>
    </div>
  );
}

/** Route table: login outside the shell, shell routes behind the auth guard. */
export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route index element={<PlaygroundPage />} />
          <Route path="documentos" element={<DocumentosPage />} />
          <Route path="documentos/:id" element={<DocumentViewerPage />} />
          <Route path="experimentos" element={<SectionPlaceholder titleKey="nav.experimentos" />} />
          <Route path="auditoria" element={<SectionPlaceholder titleKey="nav.auditoria" />} />
          <Route path="trazas" element={<SectionPlaceholder titleKey="nav.trazas" />} />
          <Route path="evaluacion" element={<SectionPlaceholder titleKey="nav.evaluacion" />} />
          <Route path="ajustes" element={<SectionPlaceholder titleKey="nav.ajustes" />} />
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
