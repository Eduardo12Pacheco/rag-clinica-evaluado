import { Command } from "cmdk";
import { ArrowRight, MessageSquare, Moon, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router";

import { t } from "../../i18n/es-EC";
import { NAV_ITEMS } from "./NavRail";

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onToggleTheme: () => void;
}

/** ⌘K/Ctrl+K palette: navigate, ask a question or toggle the theme (DESIGN §3, T19). */
export function CommandPalette({ open, onOpenChange, onToggleTheme }: CommandPaletteProps) {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const items = useMemo(() => NAV_ITEMS, []);
  const question = search.trim();

  function run(action: () => void) {
    action();
    setSearch("");
    onOpenChange(false);
  }

  return (
    <Command.Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          setSearch("");
        }
        onOpenChange(next);
      }}
      label={t("palette.title")}
      className="fixed left-1/2 top-[15%] z-[70] w-[560px] max-w-[calc(100vw-32px)] -translate-x-1/2 overflow-hidden rounded-[var(--radius-md)] border border-border bg-surface shadow-[var(--shadow-2)]"
    >
      <div className="flex items-center gap-2 border-b border-border px-3">
        <Search size={16} aria-hidden="true" className="shrink-0 text-muted" />
        <Command.Input
          value={search}
          onValueChange={setSearch}
          placeholder={t("palette.placeholder")}
          className="h-12 w-full bg-transparent text-sm text-fg outline-none placeholder:text-subtle"
        />
        <kbd className="rounded border border-border px-1 font-mono text-[11px] text-muted">{t("palette.escape")}</kbd>
      </div>
      <Command.List className="max-h-[360px] overflow-y-auto p-2">
        <Command.Empty className="px-3 py-6 text-center text-sm text-muted">
          {t("palette.empty")}
        </Command.Empty>
        <Command.Group heading={t("palette.title")} className="text-xs text-muted">
          {items.map((item) => (
            <Command.Item
              key={item.to}
              value={`${t(item.labelKey)} ${item.to}`}
              onSelect={() => run(() => void navigate(item.to))}
              className="flex cursor-pointer items-center gap-2 rounded-[var(--radius-sm)] px-2 py-2 text-sm text-fg data-[selected=true]:bg-accent-soft data-[selected=true]:text-accent"
            >
              <item.icon size={16} aria-hidden="true" />
              {t("palette.goTo", { screen: t(item.labelKey) })}
            </Command.Item>
          ))}
          <Command.Item
            value={t("palette.theme")}
            onSelect={() => run(onToggleTheme)}
            className="flex cursor-pointer items-center gap-2 rounded-[var(--radius-sm)] px-2 py-2 text-sm text-fg data-[selected=true]:bg-accent-soft data-[selected=true]:text-accent"
          >
            <Moon size={16} aria-hidden="true" />
            {t("palette.theme")}
          </Command.Item>
          {question !== "" ? (
            <Command.Item
              value={`ask ${question}`}
              onSelect={() => run(() => void navigate(`/?q=${encodeURIComponent(question)}`))}
              className="flex cursor-pointer items-center gap-2 rounded-[var(--radius-sm)] px-2 py-2 text-sm text-fg data-[selected=true]:bg-accent-soft data-[selected=true]:text-accent"
            >
              <MessageSquare size={16} aria-hidden="true" />
              {t("palette.ask", { text: question })}
              <ArrowRight size={14} aria-hidden="true" className="ml-auto text-muted" />
            </Command.Item>
          ) : null}
        </Command.Group>
      </Command.List>
      <p className="border-t border-border px-3 py-2 text-xs text-subtle">{t("palette.hint")}</p>
    </Command.Dialog>
  );
}
