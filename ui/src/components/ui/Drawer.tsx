import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { useEffect, type ReactNode } from "react";

import { t } from "../../i18n/es-EC";
import { Button } from "./Button";
import { Tooltip } from "./Tooltip";

interface DrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  description?: string;
}

/** Right-hand 480 px detail drawer; Esc closes it (DESIGN §4). */
export function Drawer({ open, onOpenChange, title, children, footer, description }: DrawerProps) {
  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onOpenChange(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onOpenChange]);

  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-[var(--overlay)]" />
        <DialogPrimitive.Content
          onEscapeKeyDown={() => onOpenChange(false)}
          className="fixed right-0 top-0 z-50 flex h-full w-[480px] max-w-full flex-col border-l border-border bg-surface shadow-[var(--shadow-2)]"
        >
          <header className="flex h-14 items-center justify-between gap-3 border-b border-border px-4">
            <DialogPrimitive.Title className="text-[15px] font-semibold text-fg">
              {title}
            </DialogPrimitive.Title>
            <Tooltip label={t("drawer.close")}>
              <DialogPrimitive.Close asChild>
                <Button variant="ghost" size="sm" iconOnly aria-label={t("drawer.close")} icon={<X size={16} />} />
              </DialogPrimitive.Close>
            </Tooltip>
          </header>
          {description ? (
            <DialogPrimitive.Description className="px-4 pt-3 text-sm text-muted">
              {description}
            </DialogPrimitive.Description>
          ) : null}
          <div className="flex-1 overflow-y-auto p-4">{children}</div>
          {footer ? <footer className="border-t border-border p-4">{footer}</footer> : null}
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
