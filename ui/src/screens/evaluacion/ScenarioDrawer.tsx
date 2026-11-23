import type { EvalQuestionResult } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Drawer } from "../../components/ui/Drawer";
import { t, type TranslationKey } from "../../i18n/es-EC";

interface ScenarioDrawerProps {
  scenario: EvalQuestionResult | null;
  onClose: () => void;
}

function IdList({ values }: { values: string[] }) {
  if (values.length === 0) {
    return <p className="text-sm text-muted">{t("evaluacion.scenarios.drawer.none")}</p>;
  }
  return (
    <ul className="space-y-1">
      {values.map((value) => (
        <li key={value} className="break-all font-mono text-xs text-fg">
          {value}
        </li>
      ))}
    </ul>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="text-xs font-medium uppercase tracking-[0.04em] text-muted">{title}</h3>
      {children}
    </section>
  );
}

function categoryLabel(category: string): string {
  return t(`category.${category}` as TranslationKey);
}

/** Scenario detail with answer, citations and gold evidence ids (S51). */
export function ScenarioDrawer({ scenario, onClose }: ScenarioDrawerProps) {
  return (
    <Drawer
      open={scenario != null}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
        }
      }}
      title={scenario ? `${scenario.id}` : t("evaluacion.scenarios.drawer.title")}
      description={scenario ? categoryLabel(scenario.category) : undefined}
    >
      {scenario ? (
        <div className="space-y-5" data-testid="scenario-drawer">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="info">{categoryLabel(scenario.category)}</Badge>
            <Badge tone={scenario.passed ? "success" : "danger"}>
              {scenario.passed
                ? t("evaluacion.scenarios.passed")
                : t("evaluacion.scenarios.failed")}
            </Badge>
            <Badge>{scenario.role}</Badge>
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-[0.04em] text-muted">
              {t("playground.question")}
            </p>
            <p className="mt-1 text-sm text-fg">{scenario.question}</p>
          </div>
          <Section title={t("evaluacion.scenarios.drawer.answer")}>
            <p className="whitespace-pre-wrap text-sm text-fg">{scenario.answer}</p>
          </Section>
          <Section title={t("evaluacion.scenarios.drawer.citations")}>
            <IdList values={scenario.citation_chunk_ids} />
          </Section>
          <Section title={t("evaluacion.scenarios.drawer.gold")}>
            <IdList values={scenario.gold_chunk_ids} />
          </Section>
          <Section title={t("evaluacion.scenarios.drawer.retrieved")}>
            <IdList values={scenario.retrieved_chunk_ids} />
          </Section>
          <Section title={t("evaluacion.scenarios.drawer.keyFacts")}>
            <IdList values={scenario.key_facts_found} />
            {scenario.key_facts_missing.length > 0 ? (
              <div>
                <p className="text-xs text-muted">{t("evaluacion.scenarios.drawer.missing")}</p>
                <IdList values={scenario.key_facts_missing} />
              </div>
            ) : null}
          </Section>
          {scenario.must_not_found.length > 0 ? (
            <Section title={t("evaluacion.scenarios.drawer.mustNot")}>
              <IdList values={scenario.must_not_found} />
            </Section>
          ) : null}
        </div>
      ) : null}
    </Drawer>
  );
}
