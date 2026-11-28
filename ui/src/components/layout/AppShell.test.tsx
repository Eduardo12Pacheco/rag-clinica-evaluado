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

describe("canonical suite shell (DESIGN §10)", () => {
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

  it("places the full-width top bar above the rail and workspace", async () => {
    const { nav, banner } = await openShell();
    const row = nav.parentElement;
    const shell = banner.parentElement;
    expect(row).not.toBeNull();
    expect(shell).not.toBeNull();
    expect(row?.parentElement).toBe(shell);
    expect(row?.className).toContain("flex");
    expect(row?.className).toContain("min-h-0");
    expect(shell?.className).toContain("flex-col");
    expect(banner.compareDocumentPosition(nav) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(banner.nextElementSibling).toBe(row);
  });

  it("uses the exact top-bar left typography and gaps", async () => {
    const { banner } = await openShell();
    const brand = within(banner).getByText(t("app.name"));
    expect(brand.className).toContain("text-[15px]");
    expect(brand.className).toContain("font-semibold");
    const product = within(banner).getByText(t("app.product"));
    expect(product.className).toContain("text-sm");
    expect(product.className).toContain("text-muted");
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
    expect(pill.className).toContain("bg-success-soft");
    expect(pill.className).toContain("text-success-fg");
    const dot = pill.querySelector(".bg-success");
    expect(dot).not.toBeNull();
    expect(dot?.className).toContain("rounded-full");
  });

  it("renders the command trigger centred at the canonical width and height", async () => {
    await openShell();
    const trigger = screen.getByTestId("command-trigger");
    expect(trigger).toHaveTextContent(t("search.placeholder"));
    expect(t("search.placeholder")).toBe("Buscar o ir a…");
    expect(trigger.className).toContain("left-1/2");
    expect(trigger.className).toContain("-translate-x-1/2");
    expect(trigger.className).toContain("w-[min(420px,36vw)]");
    expect(trigger.className).toContain("h-9");
    expect(trigger.className).toContain("bg-surface-2");
    expect(trigger).toHaveTextContent("Ctrl K");
    await waitFor(() => expect(trigger).toBeVisible());
  });

  it("renders the theme toggle as a 36 px ghost icon button", async () => {
    const { banner } = await openShell();
    const toggle = within(banner).getByRole("button", { name: t("theme.toggle") });
    expect(toggle.className).toContain("h-9");
    expect(toggle.className).toContain("w-9");
    expect(toggle.className).not.toContain("border");
    const icon = toggle.querySelector("svg");
    expect(icon).toHaveAttribute("width", "18");
    expect(icon).toHaveAttribute("height", "18");
  });

  it("shows the user's initial avatar, username and chevron in the menu trigger", async () => {
    const { banner } = await openShell();
    const trigger = await within(banner).findByRole("button", {
      name: /recepcion — Menú de usuario/,
    });
    expect(within(trigger).getByText("R")).toBeInTheDocument();
    const avatar = within(trigger).getByText("R");
    expect(avatar.className).toContain("h-7");
    expect(avatar.className).toContain("w-7");
    expect(avatar.className).toContain("rounded-full");
    expect(avatar.className).toContain("bg-accent-soft");
    expect(trigger).toHaveTextContent("recepcion");
    expect(trigger.querySelector("svg.lucide-chevron-down")).not.toBeNull();
  });

  it("marks the active rail item with a 3×20 bar inside the item and an accent-soft icon area", async () => {
    const { nav } = await openShell();
    const link = within(nav).getByRole("link", { name: t("nav.playground") });
    expect(link).toHaveAttribute("aria-current", "page");
    expect(link.className).toContain("h-11");
    const bar = within(link).getByTestId("nav-active-bar");
    expect(bar.className).toContain("h-5");
    expect(bar.className).toContain("w-[3px]");
    expect(bar.className).toContain("left-0");
    expect(bar.parentElement).toBe(link);
    const iconArea = within(link).getByTestId("nav-active-icon");
    expect(iconArea.className).toContain("h-10");
    expect(iconArea.className).toContain("w-10");
    expect(iconArea.className).toContain("bg-accent-soft");
    expect(iconArea.className).toContain("text-accent");
  });

  it("separates the primary rail items from the mandatory tail with a divider", async () => {
    const { nav } = await openShell();
    const divider = within(nav).getByTestId("nav-divider");
    expect(divider.className).toContain("border-t");
    expect(divider.className).toContain("border-border");
    expect(divider.className).toContain("mx-1");
    const experimentos = within(nav).getByRole("link", { name: t("nav.experimentos") });
    const auditoria = within(nav).getByRole("link", { name: t("nav.auditoria") });
    expect(
      experimentos.compareDocumentPosition(divider) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(divider.compareDocumentPosition(auditoria) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("renders the rail toggle as a 36 px ghost button", async () => {
    const { nav } = await openShell();
    const toggle = within(nav).getByRole("button", { name: t("nav.expand") });
    expect(toggle.className).toContain("h-9");
    expect(toggle.className).toContain("w-9");
    expect(toggle.querySelector("svg")).toHaveAttribute("width", "18");
  });
});
