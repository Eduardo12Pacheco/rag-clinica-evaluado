import { Check, Copy } from "lucide-react";
import { useState, type MouseEvent } from "react";

import { copyText } from "../../lib/clipboard";
import { t } from "../../i18n/es-EC";
import { cn } from "./utils";
import { Tooltip } from "./Tooltip";

interface ShortIdProps {
  value: string;
  /** Accessible name for the copy action, unique per row where possible. */
  label: string;
  className?: string;
}

/** First 8 characters of an identifier in mono, with the full value and a copy action (DESIGN §9). */
export function ShortId({ value, label, className }: ShortIdProps) {
  const [copied, setCopied] = useState(false);
  const short = value.length > 8 ? `${value.slice(0, 8)}…` : value;

  async function copy(event: MouseEvent<HTMLButtonElement>) {
    event.stopPropagation();
    if (await copyText(value)) {
      setCopied(true);
      window.setTimeout(() => {
        setCopied(false);
      }, 1_500);
    }
  }

  return (
    <span
      data-testid="short-id"
      title={value}
      className={cn("inline-flex min-w-0 items-center gap-1 align-middle", className)}
    >
      <span className="truncate font-mono text-xs text-muted">{short}</span>
      <Tooltip label={copied ? t("common.copied") : t("common.copy")}>
        <button
          type="button"
          aria-label={label}
          onClick={(event) => void copy(event)}
          className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-muted hover:bg-surface-2 hover:text-fg focus-visible:text-fg"
        >
          {copied ? (
            <Check size={12} aria-hidden="true" className="text-success-fg" />
          ) : (
            <Copy size={12} aria-hidden="true" />
          )}
        </button>
      </Tooltip>
    </span>
  );
}
