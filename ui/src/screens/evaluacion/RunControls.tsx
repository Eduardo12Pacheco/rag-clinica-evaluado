import { Play } from "lucide-react";
import { useState } from "react";

import type { ModelStatus } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { Select } from "../../components/ui/Select";
import { Tooltip } from "../../components/ui/Tooltip";
import { t } from "../../i18n/es-EC";

interface RunControlsProps {
  isStarting: boolean;
  models: ModelStatus | undefined;
  onStart: (kind: "quick" | "full", fake: boolean) => void;
}

/** Scope + model picker and the disabled-with-tooltip run button (S51). */
export function RunControls({ isStarting, models, onStart }: RunControlsProps) {
  const [kind, setKind] = useState<"quick" | "full">("quick");
  const [model, setModel] = useState<"fake" | "ollama">("fake");
  const offline = model === "ollama" && models != null && !models.chat.ok;

  const button = (
    <Button
      variant="primary"
      icon={<Play size={16} aria-hidden="true" />}
      isLoading={isStarting}
      disabled={offline}
      onClick={() => onStart(kind, model === "fake")}
    >
      {isStarting ? t("evaluacion.run.running") : t("evaluacion.run.button")}
    </Button>
  );

  return (
    <div className="flex flex-wrap items-center justify-end gap-2">
      <div className="w-40">
        <Select
          ariaLabel={t("evaluacion.run.kind")}
          value={kind}
          onValueChange={(value) => setKind(value as "quick" | "full")}
          options={[
            { value: "quick", label: t("evaluacion.run.quick") },
            { value: "full", label: t("evaluacion.run.full") },
          ]}
        />
      </div>
      <div className="w-56">
        <Select
          ariaLabel={t("evaluacion.run.model")}
          value={model}
          onValueChange={(value) => setModel(value as "fake" | "ollama")}
          options={[
            { value: "fake", label: t("evaluacion.run.fake") },
            { value: "ollama", label: "Ollama" },
          ]}
        />
      </div>
      {offline ? <Tooltip label={t("evaluacion.run.offline")}>{button}</Tooltip> : button}
    </div>
  );
}
