import { useState } from "react";

import { useExperimentPresets, useStartExperiment } from "../../api/hooks";
import { Button } from "../../components/ui/Button";
import { Dialog } from "../../components/ui/Dialog";
import { Field } from "../../components/ui/Field";
import { Select } from "../../components/ui/Select";
import { Switch } from "../../components/ui/Switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../../components/ui/Tabs";
import { Textarea } from "../../components/ui/Input";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";

interface NewRunDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** Dialog to start a preset or inline-YAML experiment run (S50). */
export function NewRunDialog({ open, onOpenChange }: NewRunDialogProps) {
  const presets = useExperimentPresets();
  const start = useStartExperiment();
  const { show } = useToast();
  const [tab, setTab] = useState<"preset" | "yaml">("preset");
  const [preset, setPreset] = useState("quick");
  const [yaml, setYaml] = useState("");
  const [fake, setFake] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function submit() {
    setError(null);
    if (tab === "yaml" && yaml.trim() === "") {
      setError(t("experimentos.newRun.yamlRequired"));
      return;
    }
    start.mutate(
      tab === "yaml"
        ? { spec_yaml: yaml, fake }
        : { preset: preset === "" ? "quick" : preset, fake },
      {
        onSuccess: () => {
          show(t("experimentos.newRun.started"), "success");
          onOpenChange(false);
        },
        onError: () => setError(t("experimentos.newRun.error")),
      },
    );
  }

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("experimentos.newRun.title")}
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button variant="primary" isLoading={start.isPending} onClick={submit}>
            {start.isPending ? t("experimentos.newRun.starting") : t("experimentos.newRun.submit")}
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <Tabs value={tab} onValueChange={(value) => setTab(value as "preset" | "yaml")}>
          <TabsList ariaLabel={t("experimentos.newRun.title")}>
            <TabsTrigger value="preset">{t("experimentos.newRun.tabPreset")}</TabsTrigger>
            <TabsTrigger value="yaml">{t("experimentos.newRun.tabYaml")}</TabsTrigger>
          </TabsList>
          <TabsContent value="preset">
            <div className="pt-3">
              <Field label={t("experimentos.newRun.preset")} htmlFor="experiment-preset">
                <Select
                  id="experiment-preset"
                  value={preset}
                  onValueChange={setPreset}
                  options={(presets.data ?? ["quick"]).map((item) => ({
                    value: item,
                    label: item,
                  }))}
                />
              </Field>
            </div>
          </TabsContent>
          <TabsContent value="yaml">
            <div className="pt-3">
              <Field label={t("experimentos.newRun.yaml")} htmlFor="experiment-yaml">
                <Textarea
                  id="experiment-yaml"
                  rows={10}
                  className="font-mono text-[13px]"
                  value={yaml}
                  onChange={(event) => setYaml(event.target.value)}
                />
              </Field>
            </div>
          </TabsContent>
        </Tabs>

        <div className="flex items-center justify-between gap-3 rounded-[var(--radius-sm)] border border-border px-3 py-2">
          <label htmlFor="experiment-fake" className="text-sm text-fg">
            {t("experimentos.newRun.fake")}
          </label>
          <Switch
            id="experiment-fake"
            checked={fake}
            onCheckedChange={setFake}
            ariaLabel={t("experimentos.newRun.fake")}
          />
        </div>
        {error ? (
          <p role="alert" className="text-sm text-danger-fg">
            {error}
          </p>
        ) : null}
      </div>
    </Dialog>
  );
}
