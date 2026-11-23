import { AlertCircle } from "lucide-react";

import { t } from "../../i18n/es-EC";
import { Button } from "./Button";

interface ErrorBannerProps {
  message?: string;
  onRetry?: () => void;
}

/** Inline danger-soft banner with an optional retry action (DESIGN §4 states). */
export function ErrorBanner({ message, onRetry }: ErrorBannerProps) {
  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-3 rounded-[var(--radius-sm)] bg-danger-soft px-3 py-2 text-sm text-danger-fg"
    >
      <span className="flex items-start gap-2">
        <AlertCircle size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
        <span>{message ?? t("error.body")}</span>
      </span>
      {onRetry ? (
        <Button size="sm" variant="secondary" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      ) : null}
    </div>
  );
}
