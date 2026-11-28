import { useState } from "react";

import { useSaveOpenAiKey, useTestConnection, useUpdateSettings } from "../../api/hooks";
import type { ModelStatus, SettingsPayload } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Field } from "../../components/ui/Field";
import { Input } from "../../components/ui/Input";
import { Select } from "../../components/ui/Select";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { modelStatusLabel, providerLabel } from "../../lib/labels";

interface ModelCardProps {
  settings: SettingsPayload;
  models: ModelStatus | undefined;
  isAdmin: boolean;
}

const PROVIDERS = [
  { value: "ollama", label: providerLabel("ollama") },
  { value: "openai", label: providerLabel("openai") },
  { value: "fake", label: providerLabel("fake") },
];

/** Model card: providers, models, connection probe and write-only OpenAI key (S52). */
export function ModelCard({ settings, models, isAdmin }: ModelCardProps) {
  const { show } = useToast();
  const update = useUpdateSettings();
  const saveKey = useSaveOpenAiKey();
  const connection = useTestConnection();
  const [chatModel, setChatModel] = useState(settings.values.chat_model);
  const [embeddingModel, setEmbeddingModel] = useState(settings.values.embedding_model);
  const [apiKey, setApiKey] = useState("");
  const secret = settings.values.openai_key;
  const source =
    secret.source === "env"
      ? t("ajustes.model.source.env")
      : secret.source === "file"
        ? t("ajustes.model.source.file")
        : "";

  function save(patch: Record<string, string>) {
    update.mutate(patch, {
      onSuccess: () => show(t("ajustes.model.saved"), "success"),
      onError: () => show(t("ajustes.model.saveError"), "danger"),
    });
  }

  function probe(target: "chat" | "embeddings") {
    connection.mutate(target, {
      onSuccess: (result) =>
        show(
          result.ok
            ? t("ajustes.model.testOk", { detail: result.detail, latency: result.latency_ms })
            : result.detail,
          result.ok ? "success" : "warning",
        ),
      onError: () => show(t("ajustes.model.testError"), "danger"),
    });
  }

  function submitKey() {
    if (apiKey.trim() === "") {
      return;
    }
    saveKey.mutate(apiKey.trim(), {
      onSuccess: () => {
        setApiKey("");
        show(t("ajustes.model.keySaved"), "success");
      },
      onError: () => show(t("ajustes.model.keyError"), "danger"),
    });
  }

  return (
    <Card title={t("ajustes.model.title")} className="xl:col-span-2">
      <div className="grid gap-4 md:grid-cols-2">
        <Field label={t("ajustes.model.chatProvider")} htmlFor="chat-provider">
          <Select
            id="chat-provider"
            ariaLabel={t("ajustes.model.chatProvider")}
            value={String(settings.values.chat_provider)}
            onValueChange={(value) => save({ chat_provider: value })}
            options={PROVIDERS}
            disabled={!isAdmin}
          />
        </Field>
        <Field label={t("ajustes.model.chatModel")} htmlFor="chat-model">
          <Input
            id="chat-model"
            value={chatModel}
            disabled={!isAdmin}
            onChange={(event) => setChatModel(event.target.value)}
            onBlur={() => {
              if (chatModel.trim() !== "" && chatModel !== settings.values.chat_model) {
                save({ chat_model: chatModel.trim() });
              }
            }}
          />
        </Field>
        <Field label={t("ajustes.model.embeddingProvider")} htmlFor="embedding-provider">
          <Select
            id="embedding-provider"
            ariaLabel={t("ajustes.model.embeddingProvider")}
            value={String(settings.values.embedding_provider)}
            onValueChange={(value) => save({ embedding_provider: value })}
            options={PROVIDERS}
            disabled={!isAdmin}
          />
        </Field>
        <Field label={t("ajustes.model.embeddingModel")} htmlFor="embedding-model">
          <Input
            id="embedding-model"
            value={embeddingModel}
            disabled={!isAdmin}
            onChange={(event) => setEmbeddingModel(event.target.value)}
            onBlur={() => {
              if (embeddingModel.trim() !== "" && embeddingModel !== settings.values.embedding_model) {
                save({ embedding_model: embeddingModel.trim() });
              }
            }}
          />
        </Field>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <Button variant="secondary" onClick={() => probe("chat")} isLoading={connection.isPending}>
          {t("ajustes.model.testChat")}
        </Button>
        <Button variant="secondary" onClick={() => probe("embeddings")}>
          {t("ajustes.model.testEmbeddings")}
        </Button>
        {models ? (
          <span className="text-xs text-muted" data-volatile>
            {modelStatusLabel(models.chat.provider, models.chat.model)}
          </span>
        ) : null}
      </div>

      <div className="mt-5 grid gap-3 border-t border-border pt-4 md:grid-cols-[1fr_auto] md:items-end">
        <div className="space-y-1.5">
          <Field label={t("ajustes.model.openaiKey")} htmlFor="openai-key" helper={t("ajustes.model.openaiKeyHint")}>
            <Input
              id="openai-key"
              type="password"
              autoComplete="off"
              placeholder={t("ajustes.model.openaiKeyPlaceholder")}
              value={apiKey}
              disabled={!isAdmin}
              onChange={(event) => setApiKey(event.target.value)}
            />
          </Field>
          <div className="flex items-center gap-2" data-testid="openai-key-status">
            <Badge tone={secret.configured ? "success" : "neutral"}>
              {secret.configured
                ? t("ajustes.model.configured", { source })
                : t("ajustes.model.notConfigured")}
            </Badge>
          </div>
        </div>
        <Button
          variant="primary"
          onClick={submitKey}
          disabled={!isAdmin || apiKey.trim() === ""}
          isLoading={saveKey.isPending}
        >
          {t("ajustes.model.saveKey")}
        </Button>
      </div>
    </Card>
  );
}
