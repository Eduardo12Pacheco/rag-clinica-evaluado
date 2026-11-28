import { Copy, KeyRound, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { useApiKeys, useCreateApiKey, useRevokeApiKey, useSession } from "../../api/hooks";
import type { ApiKeyRecord } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Dialog } from "../../components/ui/Dialog";
import { Field } from "../../components/ui/Field";
import { Input } from "../../components/ui/Input";
import { Select } from "../../components/ui/Select";
import { Table, type Column } from "../../components/ui/Table";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { formatRunDate } from "../formatMetrics";
import { copyText } from "../../lib/clipboard";
import { McpSnippets } from "./McpSnippets";

const ROLES = [
  { value: "patient", label: t("playground.role.patient") },
  { value: "operator", label: t("playground.role.operator") },
];

/** Access card: role-bound API keys and MCP snippets (D23, S52). */
export function AccessCard() {
  const session = useSession();
  const { show } = useToast();
  const keys = useApiKeys();
  const create = useCreateApiKey();
  const revoke = useRevokeApiKey();
  const [createOpen, setCreateOpen] = useState(false);
  const [name, setName] = useState("");
  const [role, setRole] = useState<"patient" | "operator">("operator");
  const [createdKey, setCreatedKey] = useState<string | null>(null);
  const isAdmin = session.data?.role === "admin";

  function submit() {
    if (name.trim() === "") {
      return;
    }
    create.mutate(
      { name: name.trim(), role },
      {
        onSuccess: (result) => {
          setCreateOpen(false);
          setName("");
          setCreatedKey(result.key);
          show(t("ajustes.access.keyCreated"), "success");
        },
        onError: () => show(t("ajustes.access.createError"), "danger"),
      },
    );
  }

  async function copyKey() {
    if (createdKey == null) {
      return;
    }
    const copied = await copyText(createdKey);
    show(copied ? t("common.copied") : t("ajustes.access.mcpError"), copied ? "success" : "danger");
  }

  function remove(id: string) {
    revoke.mutate(id, {
      onSuccess: () => show(t("ajustes.access.revoked"), "success"),
      onError: () => show(t("ajustes.access.revokeError"), "danger"),
    });
  }

  const columns: Column<ApiKeyRecord>[] = [
    {
      key: "name",
      header: t("ajustes.access.name"),
      render: (row) => <span className="font-medium">{row.name}</span>,
    },
    {
      key: "prefix",
      header: t("ajustes.access.prefix"),
      render: (row) => <span className="font-mono text-xs">{row.prefix}…</span>,
    },
    {
      key: "role",
      header: t("ajustes.access.role"),
      render: (row) => (
        <Badge tone={row.role === "operator" ? "warning" : "info"}>
          {row.role === "operator" ? t("ajustes.policies.operator") : t("ajustes.policies.patient")}
        </Badge>
      ),
    },
    {
      key: "created",
      header: t("ajustes.access.created"),
      render: (row) => (
        <span className="whitespace-nowrap text-muted" data-volatile>
          {formatRunDate(row.created_at)}
        </span>
      ),
    },
    {
      key: "last_used",
      header: t("ajustes.access.lastUsed"),
      render: (row) => (
        <span className="whitespace-nowrap text-muted" data-volatile>
          {row.last_used_at ? formatRunDate(row.last_used_at) : t("ajustes.access.never")}
        </span>
      ),
    },
  ];

  if (isAdmin) {
    columns.push({
      key: "actions",
      header: t("common.actions"),
      align: "right",
      render: (row) => (
        <Button
          variant="ghost"
          size="sm"
          iconOnly
          icon={<Trash2 size={16} aria-hidden="true" />}
          aria-label={`${t("ajustes.access.revoke")}: ${row.name}`}
          onClick={() => remove(row.id)}
        />
      ),
    });
  }

  return (
    <Card
      title={t("ajustes.access.title")}
      action={
        isAdmin ? (
          <Button
            variant="primary"
            size="sm"
            icon={<Plus size={16} aria-hidden="true" />}
            onClick={() => setCreateOpen(true)}
          >
            {t("ajustes.access.create")}
          </Button>
        ) : null
      }
    >
      <Table
        columns={columns}
        rows={keys.data?.items ?? []}
        getRowKey={(row) => row.id}
        isLoading={keys.isLoading}
        error={keys.isError ? t("ajustes.access.mcpError") : null}
        onRetry={() => void keys.refetch()}
        emptyMessage={t("ajustes.access.keysEmpty")}
        caption={t("ajustes.access.keys")}
        pageSize={10}
      />

      <McpSnippets />

      <Dialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        title={t("ajustes.access.createTitle")}
        description={t("ajustes.access.createBody")}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button
              variant="primary"
              onClick={submit}
              disabled={name.trim() === ""}
              isLoading={create.isPending}
            >
              {t("ajustes.access.createSubmit")}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          <Field label={t("ajustes.access.keyName")} htmlFor="api-key-name" required>
            <Input
              id="api-key-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              autoComplete="off"
            />
          </Field>
          <Field label={t("ajustes.access.keyRole")} htmlFor="api-key-role">
            <Select
              id="api-key-role"
              ariaLabel={t("ajustes.access.keyRole")}
              value={role}
              onValueChange={(value) => setRole(value as "patient" | "operator")}
              options={ROLES}
            />
          </Field>
        </div>
      </Dialog>

      <Dialog
        open={createdKey != null}
        onOpenChange={(open) => {
          if (!open) {
            setCreatedKey(null);
          }
        }}
        title={t("ajustes.access.keyOnceTitle")}
        description={t("ajustes.access.keyOnceBody")}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => void copyKey()}>
              {t("common.copy")}
            </Button>
            <Button variant="primary" onClick={() => setCreatedKey(null)}>
              {t("common.close")}
            </Button>
          </div>
        }
      >
        <div className="flex items-center gap-2 rounded-[var(--radius-sm)] border border-border bg-surface-2 p-3">
          <KeyRound size={16} aria-hidden="true" className="text-accent" />
          <code data-testid="created-api-key" className="min-w-0 flex-1 break-all font-mono text-[13px]">
            {createdKey}
          </code>
          <Button
            variant="ghost"
            size="sm"
            iconOnly
            icon={<Copy size={16} aria-hidden="true" />}
            aria-label={t("common.copy")}
            onClick={() => void copyKey()}
          />
        </div>
      </Dialog>
    </Card>
  );
}
