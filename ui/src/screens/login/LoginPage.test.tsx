import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";

import { LoginPage } from "./LoginPage";

function renderLogin() {
  const queryClient = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<p data-testid="home">Inicio</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("LoginPage", () => {
  it("renders the Spanish login form with the demo hint and disclaimer", () => {
    renderLogin();
    expect(screen.getByRole("heading", { name: "Ingresar a la consola" })).toBeInTheDocument();
    expect(screen.getByLabelText("Usuario")).toBeInTheDocument();
    expect(screen.getByLabelText("Contraseña")).toBeInTheDocument();
    expect(screen.getByText(/seed --demo-users/)).toBeInTheDocument();
    expect(screen.getByText(/Clínica ficticia con datos sintéticos/)).toBeInTheDocument();
  });

  it("shows the error banner on wrong credentials and does not navigate", async () => {
    renderLogin();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Usuario"), "recepcion");
    await user.type(screen.getByLabelText("Contraseña"), "wrong");
    await user.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Usuario o contraseña incorrectos.");
    expect(screen.queryByTestId("home")).not.toBeInTheDocument();
  });

  it("navigates to the shell after a successful login", async () => {
    renderLogin();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Usuario"), "recepcion");
    await user.type(screen.getByLabelText("Contraseña"), "correct-password");
    await user.click(screen.getByRole("button", { name: "Ingresar" }));
    expect(await screen.findByTestId("home")).toBeInTheDocument();
  });
});
