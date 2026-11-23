import { ExternalLink } from "lucide-react";

import { useHealth } from "../../api/hooks";
import { Card } from "../../components/ui/Card";
import { t } from "../../i18n/es-EC";

const THIRD_PARTY_URL =
  "https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/blob/main/docs/THIRD_PARTY.md";

/** About card: version, license inventory link and the fictional-business footer (S52). */
export function AboutCard() {
  const health = useHealth();
  return (
    <Card title={t("ajustes.about.title")}>
      <dl className="space-y-3 text-sm">
        <div className="flex items-center justify-between gap-3">
          <dt className="text-muted">{t("ajustes.about.version")}</dt>
          <dd className="font-mono text-[13px] text-fg" data-volatile>
            {health.data?.version ?? "—"}
          </dd>
        </div>
        <div className="flex items-center justify-between gap-3">
          <dt className="text-muted">{t("ajustes.about.licenses")}</dt>
          <dd>
            <a
              href={THIRD_PARTY_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-accent underline"
            >
              {t("ajustes.about.thirdParty")}
              <ExternalLink size={14} aria-hidden="true" />
            </a>
          </dd>
        </div>
      </dl>
      <p className="mt-4 border-t border-border pt-3 text-xs text-subtle">
        {t("ajustes.about.disclaimer")}
      </p>
    </Card>
  );
}
