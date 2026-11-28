import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { t } from "../../i18n/es-EC";
import { renderRoutes } from "../../test/render";

async function openShell() {
  renderRoutes("/");
  const nav = await screen.findByRole("navigation", { name: t("nav.primary") });
  const logo = screen.getByRole("img", { name: t("app.name") });
  const banner = logo.closest("header");
  if (banner == null) {
    throw new Error("top bar not found");
  }
  return { nav, banner };
}

describe("suite shell (DESIGN §9)", () => {
  it("renders the canonical filled leaf once, in the top bar only, with no rail header", async () => {
    const { nav, banner } = await openShell();
    expect(within(nav).queryByRole("img", { name: t("app.name") })).toBeNull();
    const logo = within(banner).getByRole("img", { name: t("app.name") });
    expect(logo).toHaveAttribute("width", "28");
    expect(logo.querySelector("rect")).toBeNull();
    expect(logo.querySelectorAll("path")).toHaveLength(2);
    expect(logo.querySelector("path")).toHaveAttribute("fill", "var(--accent)");
    expect(nav.querySelector("div.border-b")).toBeNull();
  });

  it("starts collapsed at every width and persists the expanded state", async () => {
    const { nav } = await openShell();
    expect(nav.className).toContain("w-16");
    expect(nav.className).not.toContain("w-[220px]");
    expect(window.localStorage.getItem("nav.expanded")).toBeNull();

    await userEvent.click(within(nav).getByRole("button", { name: t("nav.expand") }));
    expect(nav.className).toContain("w-[220px]");
    expect(window.localStorage.getItem("nav.expanded")).toBe("true");
  });

  it("restores a persisted expanded rail", async () => {
    window.localStorage.setItem("nav.expanded", "true");
    const { nav } = await openShell();
    expect(nav.className).toContain("w-[220px]");
  });

  it("shows the deterministic demo model as a success pill, never the raw provider id", async () => {
    await openShell();
    await screen.findByText(t("model.demo"));
    const pill = screen.getByTestId("model-status");
    expect(pill).toHaveTextContent(t("model.demo"));
    expect(pill).not.toHaveTextContent("Fake");
    expect(pill.querySelector(".bg-success")).not.toBeNull();
  });

  it("renders the centred command-palette trigger with the suite copy", async () => {
    await openShell();
    const trigger = screen.getByTestId("command-trigger");
    expect(trigger).toHaveTextContent(t("search.placeholder"));
    expect(t("search.placeholder")).toBe("Buscar o ir a…");
    expect(trigger.className).toContain("left-1/2");
    expect(trigger.className).toContain("-translate-x-1/2");
    expect(trigger.className).toContain("max-w-[420px]");
    await waitFor(() => expect(trigger).toBeVisible());
  });
});
