import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { t } from "../../i18n/es-EC";
import { renderRoutes } from "../../test/render";
import { AppShell } from "./AppShell";

describe("CommandPalette", () => {
  it("opens with Ctrl+K and navigates to a screen", async () => {
    renderRoutes("/documentos");
    await waitFor(() =>
      expect(screen.getByRole("navigation", { name: t("nav.primary") })).toBeInTheDocument(),
    );
    await userEvent.keyboard("{Control>}k{/Control}");
    expect(await screen.findByPlaceholderText(t("palette.placeholder"))).toBeInTheDocument();
    await userEvent.click(screen.getByText(t("palette.goTo", { screen: t("nav.ajustes") })));
    expect(await screen.findByText(t("ajustes.model.title"))).toBeInTheDocument();
  });

  it("turns typed text into a prefilled question", async () => {
    renderRoutes("/documentos");
    await waitFor(() => expect(screen.getByRole("navigation")).toBeInTheDocument());
    await userEvent.keyboard("{Control>}k{/Control}");
    await userEvent.type(
      await screen.findByPlaceholderText(t("palette.placeholder")),
      "¿Cuánto cuesta la limpieza?",
    );
    await userEvent.click(
      screen.getByText(t("palette.ask", { text: "¿Cuánto cuesta la limpieza?" })),
    );
    expect(await screen.findByLabelText(t("playground.question"))).toHaveValue(
      "¿Cuánto cuesta la limpieza?",
    );
  });

  it("renders the shell type", () => {
    expect(typeof AppShell).toBe("function");
  });
});
