import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router";

import { ToastProvider } from "../components/ui/Toast";
import { TooltipProvider } from "../components/ui/Tooltip";
import { AppRoutes } from "../router";

function Wrapper({ children, path }: { children: ReactElement; path: string }) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={[path]}>{children}</MemoryRouter>
        </ToastProvider>
      </TooltipProvider>
    </QueryClientProvider>
  );
}

/** Render a screen inside the app providers with an isolated query client. */
export function renderScreen(ui: ReactElement, path = "/") {
  return render(<Wrapper path={path}>{ui}</Wrapper>);
}

/** Render the full route table (auth guard + shell) at a given path. */
export function renderRoutes(path: string) {
  return render(
    <Wrapper path={path}>
      <AppRoutes />
    </Wrapper>,
  );
}
