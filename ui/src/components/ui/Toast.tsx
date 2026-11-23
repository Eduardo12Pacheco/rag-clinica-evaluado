import * as ToastPrimitive from "@radix-ui/react-toast";
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

import { t } from "../../i18n/es-EC";
import type { BadgeTone } from "./Badge";

export interface ToastItem {
  id: string;
  message: string;
  tone: BadgeTone;
}

interface ToastContextValue {
  show: (message: string, tone?: BadgeTone) => void;
  items: ToastItem[];
}

const ToastContext = createContext<ToastContextValue | null>(null);

const toneClasses: Record<BadgeTone, string> = {
  neutral: "border-border bg-surface text-fg",
  accent: "border-accent bg-accent-soft text-accent",
  success: "border-success bg-success-soft text-success-fg",
  warning: "border-warning bg-warning-soft text-warning-fg",
  danger: "border-danger bg-danger-soft text-danger-fg",
  info: "border-info bg-info-soft text-info-fg",
};

let counter = 0;

/** Bottom-right toast host: at most three at a time, four seconds each (DESIGN §4). */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const show = useCallback((message: string, tone: BadgeTone = "neutral") => {
    counter += 1;
    const item: ToastItem = { id: `toast-${counter}`, message, tone };
    setItems((previous) => [...previous, item].slice(-3));
  }, []);

  const remove = useCallback((id: string) => {
    setItems((previous) => previous.filter((item) => item.id !== id));
  }, []);

  const value = useMemo(() => ({ show, items }), [show, items]);

  return (
    <ToastContext.Provider value={value}>
      <ToastPrimitive.Provider duration={4000} swipeDirection="right">
        {children}
        <ToastPrimitive.Viewport className="fixed bottom-4 right-4 z-[60] m-0 flex w-80 max-w-[calc(100vw-32px)] list-none flex-col gap-2 p-0">
          {items.map((item) => (
            <ToastPrimitive.Root
              key={item.id}
              data-testid="toast"
              open
              duration={4000}
              onOpenChange={(open) => {
                if (!open) {
                  remove(item.id);
                }
              }}
              className={`flex items-start justify-between gap-3 rounded-[var(--radius-sm)] border px-3 py-2 text-sm shadow-[var(--shadow-2)] ${toneClasses[item.tone]}`}
            >
              <ToastPrimitive.Description>{item.message}</ToastPrimitive.Description>
              <ToastPrimitive.Close
                aria-label={t("toast.dismiss")}
                className="text-xs text-muted hover:text-fg"
              >
                ×
              </ToastPrimitive.Close>
            </ToastPrimitive.Root>
          ))}
        </ToastPrimitive.Viewport>
      </ToastPrimitive.Provider>
    </ToastContext.Provider>
  );
}

/** Access the toast queue; throws when used outside `ToastProvider`. */
export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (context === null) {
    throw new Error("useToast must be used inside ToastProvider");
  }
  return context;
}
