import { Lock } from "lucide-react";

import type { Classification } from "../../api/types";
import { t } from "../../i18n/es-EC";
import { Badge } from "../ui/Badge";

interface ClassificationBadgeProps {
  classification: Classification;
  compact?: boolean;
}

/** Classification badge: public = P0 info-soft, internal = P4 danger-soft + lock. */
export function ClassificationBadge({ classification, compact = false }: ClassificationBadgeProps) {
  if (classification === "internal") {
    return (
      <Badge
        tone="danger"
        icon={<Lock size={12} aria-hidden="true" />}
        title={t("badge.classification.p4")}
      >
        {compact ? t("badge.classification.internal") : t("badge.classification.p4")}
      </Badge>
    );
  }
  return (
    <Badge tone="info" title={t("badge.classification.p0")}>
      {compact ? t("badge.classification.public") : t("badge.classification.p0")}
    </Badge>
  );
}
