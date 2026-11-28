import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { ChevronDown, LogOut, Search } from "lucide-react";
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

/** Platform-aware command-palette shortcut shown in the top bar (DESIGN §10). */
export function commandHint(): string {
  if (typeof navigator !== "undefined" && /Mac|iPhone|iPad/i.test(navigator.userAgent)) {
    return "⌘K";
  }
  return t("search.hint");
}

/** 56 px full-width top bar: brand, centred search, model status, demo pill, theme and user menu (DESIGN §10). */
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

  const displayName = session.data?.name ?? t("login.required");
  const initial = displayName.trim().charAt(0).toUpperCase() || "?";
  const modelPillClass = modelOnline
    ? "bg-success-soft text-success-fg"
    : "bg-danger-soft text-danger-fg";
  const dotClass = modelOnline ? "bg-success" : "bg-danger";

  return (
    <header className="relative flex h-14 w-full shrink-0 items-center border-b border-border bg-surface px-4">
      <div className="flex min-w-0 items-center">
        <LogoMark size={28} />
        <span className="ml-2.5 truncate text-[15px] font-semibold leading-[22px] text-fg">
          {t("app.name")}
        </span>
        <span className="ml-2 hidden truncate text-sm leading-[22px] text-muted md:inline">
          {t("app.product")}
        </span>
      </div>

      <button
        type="button"
        data-testid="command-trigger"
        aria-label={t("search.placeholder")}
        className="absolute left-1/2 top-1/2 flex h-9 w-[min(420px,36vw)] -translate-x-1/2 -translate-y-1/2 items-center gap-2 rounded-[var(--radius-sm)] border border-border bg-surface-2 px-3 text-sm text-subtle hover:border-accent"
        onClick={onOpenPalette}
      >
        <Search size={16} aria-hidden="true" />
        <span className="truncate">{t("search.placeholder")}</span>
        <kbd className="ml-auto rounded border border-border px-1 font-mono text-[11px] text-muted">
          {commandHint()}
        </kbd>
      </button>

      <div className="ml-auto flex items-center gap-2">
        {modelOnline || fake ? (
          <span
            data-testid="model-status"
            className={`inline-flex h-6 items-center gap-1.5 rounded-[var(--radius-pill)] px-2 text-xs font-medium ${modelPillClass}`}
          >
            <span aria-hidden="true" className={`h-2 w-2 rounded-full ${dotClass}`} />
            <span className="max-w-[220px] truncate">{modelLabel}</span>
          </span>
        ) : (
          <Tooltip label={t("model.offline")}>
            <button
              type="button"
              data-testid="model-status"
              onClick={() => navigate("/ajustes")}
              className={`inline-flex h-6 items-center gap-1.5 rounded-[var(--radius-pill)] px-2 text-xs font-medium ${modelPillClass}`}
            >
              <span aria-hidden="true" className={`h-2 w-2 rounded-full ${dotClass}`} />
              <span className="max-w-[220px] truncate">{modelLabel}</span>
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
              aria-label={`${displayName} — ${t("user.menu")}`}
              className="inline-flex h-9 items-center gap-2 rounded-[var(--radius-sm)] px-2 text-sm text-fg hover:bg-surface-2"
            >
              <span
                data-testid="user-avatar"
                aria-hidden="true"
                className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-accent-soft text-xs font-semibold text-accent"
              >
                {initial}
              </span>
              <span className="hidden max-w-[140px] truncate sm:inline">{displayName}</span>
              <ChevronDown size={16} aria-hidden="true" className="text-muted" />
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
