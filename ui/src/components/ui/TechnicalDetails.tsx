import { ChevronRight } from "lucide-react";
import { useState } from "react";

import { t } from "../../i18n/es-EC";

interface TechnicalDetailsProps {
  data: unknown;
  className?: string;
}

/** Collapsed JSON block: machine data never renders expanded by default (DESIGN §10). */
export function TechnicalDetails({ data, className }: TechnicalDetailsProps) {
  const [open, setOpen] = useState(false);

  return (
    <div className={className}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] px-1.5 py-0.5 text-xs text-muted transition-colors hover:bg-surface-2 hover:text-fg"
      >
        <ChevronRight
          size={12}
          aria-hidden="true"
          className={`transition-transform ${open ? "rotate-90" : ""}`}
        />
        {t("common.technicalDetails")}
      </button>
      {open ? (
        <pre className="mt-1 max-h-52 overflow-auto rounded bg-surface-2 p-2 font-mono text-xs text-fg">
          {JSON.stringify(data, null, 2)}
        </pre>
      ) : null}
    </div>
  );
}
