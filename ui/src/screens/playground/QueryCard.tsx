import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { ChevronDown, Send } from "lucide-react";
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

const VISIBLE_EXAMPLES = 3;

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

  function chooseExample(key: TranslationKey) {
    onQuestionChange(t(key));
    textareaRef.current?.focus();
  }

  const visible = EXAMPLES.slice(0, VISIBLE_EXAMPLES);
  const overflow = EXAMPLES.slice(VISIBLE_EXAMPLES);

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
            {visible.map((key) => (
              <Button
                key={key}
                variant="ghost"
                size="sm"
                className="max-w-full justify-start truncate"
                onClick={() => chooseExample(key)}
              >
                {t(key)}
              </Button>
            ))}
            {overflow.length > 0 ? (
              <DropdownMenu.Root>
                <DropdownMenu.Trigger asChild>
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={t("playground.examples.more")}
                    icon={
                      <ChevronDown size={14} aria-hidden="true" className="order-2 text-muted" />
                    }
                  >
                    {t("playground.examples.more")}
                  </Button>
                </DropdownMenu.Trigger>
                <DropdownMenu.Portal>
                  <DropdownMenu.Content
                    align="start"
                    sideOffset={4}
                    className="z-50 min-w-[260px] rounded-[var(--radius-sm)] border border-border bg-surface p-1 shadow-[var(--shadow-2)]"
                  >
                    {overflow.map((key) => (
                      <DropdownMenu.Item
                        key={key}
                        onSelect={() => chooseExample(key)}
                        className="cursor-pointer select-none rounded px-2 py-1.5 text-sm text-fg outline-none data-[highlighted]:bg-surface-2"
                      >
                        {t(key)}
                      </DropdownMenu.Item>
                    ))}
                  </DropdownMenu.Content>
                </DropdownMenu.Portal>
              </DropdownMenu.Root>
            ) : null}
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
