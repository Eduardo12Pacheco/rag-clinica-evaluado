import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";

import { server } from "./test/setup";
import { API_BASE } from "./api/types";
import { TooltipProvider } from "./components/ui/Tooltip";
import { AppRoutes } from "./router";

function renderAt(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

describe("AppRoutes", () => {
  it("redirects anonymous visitors to the login screen", async () => {
    server.use(
      http.get(`${API_BASE}/auth/me`, () =>
        HttpResponse.json({ error: { code: "unauthorized", message: "No" } }, { status: 401 }),
      ),
    );
    renderAt("/documentos");
    expect(await screen.findByRole("heading", { name: "Ingresar a la consola" })).toBeInTheDocument();
  });

  it("renders the app shell and navigation for a session", async () => {
    renderAt("/");
    expect(await screen.findByRole("navigation", { name: "Navegación principal" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Playground" })).toBeInTheDocument();
    expect(screen.getByText("Documentos")).toBeInTheDocument();
    expect(screen.getByText("Auditoría")).toBeInTheDocument();
    expect(screen.getByText("Ajustes")).toBeInTheDocument();
  });

  it("renders the 404 screen for unknown routes", async () => {
    renderAt("/ruta-inexistente");
    expect(await screen.findByText("Página no encontrada")).toBeInTheDocument();
  });
});
