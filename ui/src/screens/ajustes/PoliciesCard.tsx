import { Lock } from "lucide-react";

import { Badge } from "../../components/ui/Badge";
import { Card } from "../../components/ui/Card";
import { t } from "../../i18n/es-EC";

const GUARDS = [
  "ajustes.policies.guard.injection",
  "ajustes.policies.guard.emergency",
  "ajustes.policies.guard.medical",
  "ajustes.policies.guard.access",
  "ajustes.policies.guard.output",
] as const;

/** Read-only view of the active policy table and guardrails (S52). */
export function PoliciesCard() {
  return (
    <Card title={t("ajustes.policies.title")}>
      <table className="w-full border-collapse text-left text-sm">
        <caption className="pb-2 text-left text-xs font-medium uppercase tracking-[0.04em] text-muted">
          {t("ajustes.policies.role")}
        </caption>
        <thead>
          <tr className="border-b border-border">
            <th scope="col" className="px-2 py-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
              {t("ajustes.policies.role")}
            </th>
            <th scope="col" className="px-2 py-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
              {t("ajustes.policies.classifications")}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr className="h-11 border-b border-border">
            <td className="px-2 py-2">{t("ajustes.policies.patient")}</td>
            <td className="px-2 py-2">
              <Badge tone="info">{t("ajustes.policies.public")}</Badge>
            </td>
          </tr>
          <tr className="h-11 border-b border-border">
            <td className="px-2 py-2">{t("ajustes.policies.operator")}</td>
            <td className="px-2 py-2">
              <Badge tone="danger" icon={<Lock size={12} aria-hidden="true" />}>
                {t("ajustes.policies.publicInternal")}
              </Badge>
            </td>
          </tr>
        </tbody>
      </table>
      <h4 className="mt-4 text-[15px] font-semibold text-fg">{t("ajustes.policies.guardrails")}</h4>
      <ul className="mt-2 grid gap-1.5 text-sm text-muted sm:grid-cols-2">
        {GUARDS.map((key) => (
          <li key={key} className="flex items-start gap-2">
            <Lock size={14} aria-hidden="true" className="mt-0.5 shrink-0 text-accent" />
            {t(key)}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-subtle">{t("ajustes.policies.readOnly")}</p>
    </Card>
  );
}
