import { Copy } from "lucide-react";
import { useState } from "react";

import { useMcpSnippet } from "../../api/hooks";
import { Button } from "../../components/ui/Button";
import { Field } from "../../components/ui/Field";
import { Select } from "../../components/ui/Select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../../components/ui/Tabs";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { copyText } from "../../lib/clipboard";

const CLIENTS = [
  { value: "claude-desktop", label: "Claude Desktop" },
  { value: "claude-code", label: "Claude Code" },
  { value: "cursor", label: "Cursor" },
  { value: "vscode", label: "VS Code" },
  { value: "generic", label: "Genérico" },
];

const TRANSPORTS = [
  { value: "stdio", label: "stdio" },
  { value: "http", label: "HTTP" },
];

const ROLES = [
  { value: "patient", label: t("playground.role.patient") },
  { value: "operator", label: t("playground.role.operator") },
];

/** MCP client snippets with copy buttons, same source as `mcp config` (S46, T19). */
export function McpSnippets() {
  const { show } = useToast();
  const [client, setClient] = useState("claude-desktop");
  const [transport, setTransport] = useState<"stdio" | "http">("stdio");
  const [role, setRole] = useState<"patient" | "operator">("patient");
  const snippet = useMcpSnippet(client, transport, role);
  const disabled = client === "claude-desktop" && transport === "http";

  async function copy() {
    if (snippet.data == null) {
      return;
    }
    const copied = await copyText(snippet.data.snippet);
    show(copied ? t("ajustes.access.mcpCopied") : t("ajustes.access.mcpError"), copied ? "success" : "danger");
  }

  return (
    <div className="space-y-3 border-t border-border pt-4" data-testid="mcp-snippets">
      <h4 className="text-[15px] font-semibold text-fg">{t("ajustes.access.mcp")}</h4>
      <Tabs value={client} onValueChange={setClient}>
        <TabsList ariaLabel={t("ajustes.access.mcpClient")}>
          {CLIENTS.map((item) => (
            <TabsTrigger key={item.value} value={item.value}>
              {item.label}
            </TabsTrigger>
          ))}
        </TabsList>
      <div className="mt-3 flex flex-wrap items-end gap-3">
        <div className="w-36">
          <Field label={t("ajustes.access.mcpTransport")} htmlFor="mcp-transport">
            <Select
              id="mcp-transport"
              ariaLabel={t("ajustes.access.mcpTransport")}
              value={transport}
              onValueChange={(value) => setTransport(value as "stdio" | "http")}
              options={TRANSPORTS}
            />
          </Field>
        </div>
        <div className="w-40">
          <Field label={t("ajustes.access.mcpRole")} htmlFor="mcp-role">
            <Select
              id="mcp-role"
              ariaLabel={t("ajustes.access.mcpRole")}
              value={role}
              onValueChange={(value) => setRole(value as "patient" | "operator")}
              options={ROLES}
            />
          </Field>
        </div>
        <Button
          variant="secondary"
          icon={<Copy size={16} aria-hidden="true" />}
          onClick={() => void copy()}
          disabled={snippet.data == null || snippet.isError}
        >
          {t("ajustes.access.mcpCopy")}
        </Button>
      </div>
      {disabled ? (
        <p className="text-xs text-warning-fg" role="status">
          {t("ajustes.access.adminOnly")}
        </p>
      ) : null}
      {CLIENTS.map((item) => (
        <TabsContent key={item.value} value={item.value}>
          {item.value === client ? (
            snippet.isError ? (
              <p className="text-xs text-danger-fg" role="alert">
                {t("ajustes.access.mcpError")}
              </p>
            ) : (
              <pre
                data-testid="mcp-snippet"
                tabIndex={0}
                aria-label={t("ajustes.access.mcp")}
                className="max-h-56 overflow-auto rounded-[var(--radius-sm)] border border-border bg-surface-2 p-3 font-mono text-[13px] leading-5 text-fg"
              >
                {snippet.data?.snippet ?? t("common.loading")}
              </pre>
            )
          ) : null}
        </TabsContent>
      ))}
      </Tabs>
    </div>
  );
}
