import { useState, type FormEvent } from "react";

import { useUploadDocument } from "../../api/hooks";
import type { Classification } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { Dialog } from "../../components/ui/Dialog";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { Field } from "../../components/ui/Field";
import { Input } from "../../components/ui/Input";
import { Select } from "../../components/ui/Select";
import { Switch } from "../../components/ui/Switch";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";

interface UploadDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

function fileExtension(name: string): string {
  const index = name.lastIndexOf(".");
  return index === -1 ? "" : name.slice(index).toLowerCase();
}

/** Upload dialog for Markdown, PDF, HTML and DOCX sources (S49). */
export function UploadDialog({ open, onOpenChange }: UploadDialogProps) {
  const upload = useUploadDocument();
  const { show } = useToast();
  const [file, setFile] = useState<File | null>(null);
  const [classification, setClassification] = useState<"" | Classification>("");
  const [docId, setDocId] = useState("");
  const [title, setTitle] = useState("");
  const [allowFlagged, setAllowFlagged] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [classificationError, setClassificationError] = useState<string | null>(null);

  function resetForm() {
    setFile(null);
    setClassification("");
    setDocId("");
    setTitle("");
    setAllowFlagged(false);
    setFileError(null);
    setClassificationError(null);
    upload.reset();
  }

  function changeOpen(next: boolean) {
    onOpenChange(next);
    if (!next) {
      resetForm();
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    let valid = true;
    if (file === null) {
      setFileError(t("documentos.upload.fileRequired"));
      valid = false;
    } else {
      setFileError(null);
    }
    const needsClassification = file !== null && fileExtension(file.name) !== ".md";
    if (needsClassification && classification === "") {
      setClassificationError(t("documentos.upload.classificationRequired"));
      valid = false;
    } else {
      setClassificationError(null);
    }
    if (!valid || file === null) {
      return;
    }

    const body = new FormData();
    body.append("file", file);
    if (classification !== "") {
      body.append("classification", classification);
    }
    if (docId.trim() !== "") {
      body.append("doc_id", docId.trim());
    }
    if (title.trim() !== "") {
      body.append("title", title.trim());
    }
    body.append("allow_flagged", allowFlagged ? "true" : "false");

    upload.mutate(body, {
      onSuccess: (outcome) => {
        if (outcome.action === "quarantined") {
          show(t("documentos.upload.quarantined"), "warning");
        } else {
          show(t("documentos.upload.success", { action: outcome.action }), "success");
        }
        changeOpen(false);
      },
    });
  }

  return (
    <Dialog
      open={open}
      onOpenChange={changeOpen}
      title={t("documentos.upload.title")}
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => changeOpen(false)}>
            {t("common.cancel")}
          </Button>
          <Button
            type="submit"
            form="upload-document-form"
            variant="primary"
            isLoading={upload.isPending}
            disabled={upload.isPending}
          >
            {upload.isPending ? t("documentos.upload.uploading") : t("documentos.upload.submit")}
          </Button>
        </div>
      }
    >
      <form id="upload-document-form" className="space-y-4" onSubmit={submit} noValidate>
        {upload.error ? <ErrorBanner message={t("documentos.upload.error")} /> : null}
        <Field
          label={t("documentos.upload.file")}
          htmlFor="upload-file"
          helper={t("documentos.upload.fileHint")}
          error={fileError ?? undefined}
          required
        >
          <Input
            id="upload-file"
            type="file"
            accept=".md,.pdf,.html,.htm,.docx"
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              setFileError(null);
            }}
          />
        </Field>
        <Field
          label={t("documentos.upload.classification")}
          htmlFor="upload-classification"
          helper={t("documentos.upload.classificationHint")}
          error={classificationError ?? undefined}
        >
          <Select
            id="upload-classification"
            value={classification}
            onValueChange={(value) => {
              setClassification(value as "" | Classification);
              setClassificationError(null);
            }}
            placeholder={t("documentos.upload.classificationPlaceholder")}
            options={[
              { value: "public", label: t("documentos.upload.public") },
              { value: "internal", label: t("documentos.upload.internal") },
            ]}
          />
        </Field>
        <Field label={t("documentos.upload.docId")} htmlFor="upload-doc-id">
          <Input
            id="upload-doc-id"
            value={docId}
            onChange={(event) => setDocId(event.target.value)}
            maxLength={80}
          />
        </Field>
        <Field label={t("documentos.upload.docTitle")} htmlFor="upload-title">
          <Input
            id="upload-title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={200}
          />
        </Field>
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-0.5">
            <p className="text-[13px] font-medium text-muted">{t("documentos.upload.allowFlagged")}</p>
            <p className="text-xs text-subtle">{t("documentos.upload.allowFlaggedHint")}</p>
          </div>
          <Switch
            checked={allowFlagged}
            onCheckedChange={setAllowFlagged}
            ariaLabel={t("documentos.upload.allowFlagged")}
          />
        </div>
      </form>
    </Dialog>
  );
}
