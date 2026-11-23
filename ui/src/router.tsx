import { Link, Navigate, Outlet, Route, Routes, useLocation } from "react-router";

import { useSession } from "./api/hooks";
import { AppShell } from "./components/layout/AppShell";
import { buttonVariants } from "./components/ui/Button";
import { EmptyState } from "./components/ui/EmptyState";
import { Skeleton } from "./components/ui/Skeleton";
import { t } from "./i18n/es-EC";
import { AjustesPage } from "./screens/ajustes/AjustesPage";
import { AuditoriaPage } from "./screens/auditoria/AuditoriaPage";
import { DocumentosPage } from "./screens/documentos/DocumentosPage";
import { DocumentViewerPage } from "./screens/documentos/DocumentViewerPage";
import { EvaluacionPage } from "./screens/evaluacion/EvaluacionPage";
import { ExperimentosPage } from "./screens/experimentos/ExperimentosPage";
import { LoginPage } from "./screens/login/LoginPage";
import { PlaygroundPage } from "./screens/playground/PlaygroundPage";
import { TrazasPage } from "./screens/trazas/TrazasPage";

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
          <Route path="experimentos" element={<ExperimentosPage />} />
          <Route path="auditoria" element={<AuditoriaPage />} />
          <Route path="trazas" element={<TrazasPage />} />
          <Route path="trazas/:id" element={<TrazasPage />} />
          <Route path="evaluacion" element={<EvaluacionPage />} />
          <Route path="ajustes" element={<AjustesPage />} />
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
