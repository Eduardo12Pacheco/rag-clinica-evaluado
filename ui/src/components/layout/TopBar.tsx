import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { ChevronDown, LogOut, Search, User } from "lucide-react";
import { useNavigate } from "react-router";

import { useLogout, useModelStatus, useReady, useSession } from "../../api/hooks";
import { t, type TranslationKey } from "../../i18n/es-EC";
import { Tooltip } from "../ui/Tooltip";
import { LogoMark } from "./LogoMark";
import { ThemeToggle, type Theme } from "./ThemeToggle";

interface TopBarProps {
  theme: Theme;
  onToggleTheme: () => void;
  onOpenPalette: () => void;
}

const ROLE_KEYS: Record<string, TranslationKey> = {
  recepcion: "user.role.recepcion",
  clinician: "user.role.clinician",
  admin: "user.role.admin",
};

/** 56 px top bar: brand, search, model status, demo pill, theme and user menu (DESIGN §3). */
export function TopBar({ theme, onToggleTheme, onOpenPalette }: TopBarProps) {
  const navigate = useNavigate();
  const session = useSession();
  const ready = useReady();
  const models = useModelStatus(session.data != null);
  const logout = useLogout();

  const fake = ready.data?.chat.provider === "fake" || models.data?.chat.provider === "fake";
  const online = ready.data?.chat.ok ?? false;
  const modelName =
    models.data?.chat.model ?? ready.data?.chat.model ?? t("model.offline");
  const role = session.data?.role;

  const modelOnline = fake || online;
  const modelLabel = fake
    ? t("model.demo")
    : online
      ? t("model.online", { model: modelName })
      : t("model.offline");

  return (
    <header className="relative flex h-14 shrink-0 items-center gap-4 border-b border-border bg-surface px-4">
      <div className="flex min-w-0 items-center gap-2">
        <LogoMark size={28} />
        <span className="truncate text-sm font-semibold text-fg">{t("app.name")}</span>
        <span className="hidden truncate text-sm text-muted md:inline">{t("app.product")}</span>
      </div>

      <button
        type="button"
        data-testid="command-trigger"
        className="absolute left-1/2 top-1/2 hidden h-9 w-full max-w-[420px] -translate-x-1/2 -translate-y-1/2 items-center gap-2 rounded-[var(--radius-sm)] border border-border bg-surface-2 px-3 text-sm text-subtle hover:border-accent xl:flex"
        onClick={onOpenPalette}
      >
        <Search size={16} aria-hidden="true" />
        <span className="truncate">{t("search.placeholder")}</span>
        <kbd className="ml-auto rounded border border-border px-1 font-mono text-[11px] text-muted">
          {t("search.hint")}
        </kbd>
      </button>

      <div className="ml-auto flex items-center gap-2">
        <button
          type="button"
          aria-label={t("search.placeholder")}
          className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-sm)] text-muted hover:bg-surface-2 hover:text-fg xl:hidden"
          onClick={onOpenPalette}
        >
          <Search size={18} aria-hidden="true" />
        </button>
        {fake ? (
          <span
            data-testid="model-status"
            className="inline-flex h-6 items-center gap-1.5 rounded-[var(--radius-pill)] border border-border px-2 text-xs text-muted"
          >
            <span aria-hidden="true" className={`h-2 w-2 rounded-full ${modelOnline ? "bg-success" : "bg-danger"}`} />
            <span className="max-w-[220px] truncate">{modelLabel}</span>
          </span>
        ) : (
          <Tooltip label={online ? t("model.online", { model: modelName }) : t("model.offline")}>
            <button
              type="button"
              data-testid="model-status"
              onClick={() => navigate("/ajustes")}
              className="inline-flex h-6 items-center gap-1.5 rounded-[var(--radius-pill)] border border-border px-2 text-xs text-muted"
            >
              <span
                aria-hidden="true"
                className={`h-2 w-2 rounded-full ${modelOnline ? "bg-success" : "bg-danger"}`}
              />
              <span className="max-w-[180px] truncate">{modelLabel}</span>
            </button>
          </Tooltip>
        )}
        <span className="inline-flex h-5 items-center rounded-[var(--radius-pill)] bg-accent-soft px-2 text-xs font-medium text-accent">
          {t("demo.pill")}
        </span>
        <ThemeToggle
          theme={theme}
          onToggle={onToggleTheme}
          label={t("theme.toggle")}
          lightLabel={t("theme.light")}
          darkLabel={t("theme.dark")}
        />
        <DropdownMenu.Root>
          <DropdownMenu.Trigger asChild>
            <button
              type="button"
              aria-label={`${session.data?.name ?? t("login.required")} — ${t("user.menu")}`}
              className="inline-flex h-9 items-center gap-2 rounded-[var(--radius-sm)] px-2 text-sm text-fg hover:bg-surface-2"
            >
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-accent-soft text-accent">
                <User size={14} aria-hidden="true" />
              </span>
              <span className="hidden max-w-[140px] truncate sm:inline">
                {session.data?.name ?? t("login.required")}
              </span>
              <ChevronDown size={14} aria-hidden="true" className="text-muted" />
            </button>
          </DropdownMenu.Trigger>
          <DropdownMenu.Portal>
            <DropdownMenu.Content
              align="end"
              sideOffset={6}
              className="z-50 min-w-[180px] rounded-[var(--radius-sm)] border border-border bg-surface p-1 shadow-[var(--shadow-2)]"
            >
              <DropdownMenu.Label className="px-2 py-1 text-xs text-muted">
                {role ? t(ROLE_KEYS[role] ?? "user.menu") : t("user.menu")}
              </DropdownMenu.Label>
              <DropdownMenu.Item
                onSelect={() => {
                  logout.mutate();
                  navigate("/login");
                }}
                className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-sm text-fg outline-none data-[highlighted]:bg-surface-2"
              >
                <LogOut size={14} aria-hidden="true" />
                {t("user.logout")}
              </DropdownMenu.Item>
            </DropdownMenu.Content>
          </DropdownMenu.Portal>
        </DropdownMenu.Root>
      </div>
    </header>
  );
}
