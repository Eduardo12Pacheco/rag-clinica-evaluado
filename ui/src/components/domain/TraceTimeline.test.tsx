import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TraceTimeline } from "./TraceTimeline";

describe("TraceTimeline", () => {
  it("keeps JSON behind a collapsed technical-details control", () => {
    render(
      <TraceTimeline
        steps={[
          {
            node: "guard_input",
            duration_ms: 10.4,
            summary: "Sin bloqueos",
            data: { action: "pass", rule: null },
          },
        ]}
      />,
    );

    expect(screen.getByText("Sin bloqueos")).toBeInTheDocument();
    expect(screen.getByText("10,4 ms")).toBeInTheDocument();
    expect(screen.queryByText(/"action": "pass"/)).not.toBeInTheDocument();

    const details = screen.getByRole("button", { name: "Detalles técnicos" });
    expect(details).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(details);
    expect(details).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(/"action": "pass"/)).toBeInTheDocument();
  });

  it("does not draw a duration bar for a zero measurement", () => {
    const { container } = render(
      <TraceTimeline steps={[{ node: "intake", duration_ms: 0, summary: "Sin detalle" }]} />,
    );

    expect(screen.getByText("—")).toBeInTheDocument();
    expect(container.querySelectorAll("[data-trace-bar]")).toHaveLength(0);
  });
});
