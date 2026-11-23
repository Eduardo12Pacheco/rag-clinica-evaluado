import { WifiOff } from "lucide-react";
import { Link } from "react-router";

import { t } from "../../i18n/es-EC";

interface OfflineBannerProps {
  show?: boolean;
}

/** Warning banner when the local model is unavailable (DESIGN §4). */
export function OfflineBanner({ show = true }: OfflineBannerProps) {
  if (!show) {
    return null;
  }
  return (
    <div
      role="status"
      className="flex items-center gap-2 rounded-[var(--radius-sm)] bg-warning-soft px-3 py-2 text-sm text-warning-fg"
    >
      <WifiOff size={16} aria-hidden="true" />
      <span>{t("error.offline")}</span>
      <Link to="/ajustes" className="ml-auto font-medium underline">
        {t("error.offline.action")}
      </Link>
    </div>
  );
}
