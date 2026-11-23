import { Send } from "lucide-react";
import { useRef, type FormEvent, type KeyboardEvent } from "react";

import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Field } from "../../components/ui/Field";
import { Textarea } from "../../components/ui/Input";
import { t, type TranslationKey } from "../../i18n/es-EC";

const EXAMPLES: TranslationKey[] = [
  "playground.example.1",
  "playground.example.2",
  "playground.example.3",
  "playground.example.4",
  "playground.example.5",
  "playground.example.6",
];

interface QueryCardProps {
  question: string;
  onQuestionChange: (value: string) => void;
  onSubmit: () => void;
  isStreaming: boolean;
}

/** Query card: auto-grow textarea, example chips and the only primary action (S48). */
export function QueryCard({ question, onQuestionChange, onSubmit, isStreaming }: QueryCardProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const canSubmit = question.trim() !== "" && !isStreaming;

  function submit(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    if (canSubmit) {
      onSubmit();
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <Card>
      <form className="space-y-3" onSubmit={submit} noValidate>
        <Field label={t("playground.question")} htmlFor="playground-question">
          <Textarea
            id="playground-question"
            ref={textareaRef}
            value={question}
            rows={3}
            placeholder={t("playground.placeholder")}
            onChange={(event) => onQuestionChange(event.target.value)}
            onKeyDown={onKeyDown}
            maxLength={1000}
            className="min-h-[84px]"
          />
        </Field>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-center gap-1.5">
            <span className="text-xs font-medium uppercase tracking-[0.04em] text-muted">
              {t("playground.examples")}
            </span>
            {EXAMPLES.map((key) => (
              <Button
                key={key}
                variant="ghost"
                size="sm"
                className="max-w-full justify-start truncate"
                onClick={() => {
                  onQuestionChange(t(key));
                  textareaRef.current?.focus();
                }}
              >
                {t(key)}
              </Button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <span className="hidden text-xs text-subtle sm:inline">{t("playground.submitHint")}</span>
            <Button
              type="submit"
              variant="primary"
              icon={<Send size={16} aria-hidden="true" />}
              isLoading={isStreaming}
              disabled={!canSubmit}
            >
              {isStreaming ? t("playground.asking") : t("playground.ask")}
            </Button>
          </div>
        </div>
      </form>
    </Card>
  );
}
