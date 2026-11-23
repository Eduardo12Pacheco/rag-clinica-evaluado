import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { Button } from "./Button";
import { Drawer } from "./Drawer";
import { Table, type Column } from "./Table";
import { ToastProvider, useToast } from "./Toast";
import { TooltipProvider } from "./Tooltip";

interface Row {
  id: string;
  title: string;
}

const columns: Column<Row>[] = [
  { key: "title", header: "Título", render: (row) => row.title },
  { key: "id", header: "ID", render: (row) => row.id, align: "right" },
];

describe("Button", () => {
  it("keeps its label in layout while loading and shows a spinner", () => {
    render(
      <Button variant="primary" isLoading>
        Guardar
      </Button>,
    );
    const button = screen.getByRole("button", { name: "Guardar" });
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(screen.getByText("Guardar")).toHaveClass("opacity-0");
    expect(button.querySelector("svg.animate-spin")).not.toBeNull();
  });
});

describe("Table", () => {
  it("renders skeleton rows while loading", () => {
    render(<Table columns={columns} rows={[]} getRowKey={(row) => row.id} isLoading />);
    expect(screen.getAllByTestId("table-loading")).toHaveLength(4);
  });

  it("renders the empty state inside the table frame", () => {
    render(<Table columns={columns} rows={[]} getRowKey={(row) => row.id} />);
    expect(screen.getByTestId("table-empty")).toHaveTextContent("No hay registros");
  });

  it("renders the error frame with a retry action", async () => {
    const onRetry = vi.fn();
    render(
      <Table
        columns={columns}
        rows={[]}
        getRowKey={(row) => row.id}
        error="No se pudo cargar"
        onRetry={onRetry}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(screen.getByTestId("table-error")).toHaveTextContent("No se pudo cargar");
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("renders rows and right-aligns numeric columns", () => {
    render(
      <Table columns={columns} rows={[{ id: "D01", title: "Horarios" }]} getRowKey={(row) => row.id} />,
    );
    expect(screen.getByText("Horarios")).toBeInTheDocument();
    expect(screen.getByText("D01").closest("td")).toHaveClass("text-right");
  });
});

describe("Drawer", () => {
  it("closes on Escape", async () => {
    const onOpenChange = vi.fn();
    render(
      <TooltipProvider>
        <Drawer open onOpenChange={onOpenChange} title="Detalle">
          <p>Contenido</p>
        </Drawer>
      </TooltipProvider>,
    );
    expect(screen.getByText("Detalle")).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape", code: "Escape" });
    await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
  });
});

function ToastHarness() {
  const { show } = useToast();
  const [count, setCount] = useState(0);
  return (
    <button
      type="button"
      onClick={() => {
        const next = count + 1;
        setCount(next);
        show(`Mensaje ${next}`);
      }}
    >
      Mostrar
    </button>
  );
}

describe("Toast", () => {
  it("caps the queue at three notifications", async () => {
    render(
      <ToastProvider>
        <ToastHarness />
      </ToastProvider>,
    );
    const button = screen.getByRole("button", { name: "Mostrar" });
    await userEvent.click(button);
    await userEvent.click(button);
    await userEvent.click(button);
    await userEvent.click(button);
    expect(screen.getAllByTestId("toast")).toHaveLength(3);
  });
});
