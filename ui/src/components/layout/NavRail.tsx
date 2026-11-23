import {
  Activity,
  ChevronsLeft,
  ChevronsRight,
  FileText,
  FlaskConical,
  Gauge,
  MessageSquare,
  Settings,
  ShieldCheck,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { NavLink } from "react-router";

import { t, type TranslationKey } from "../../i18n/es-EC";
import { Tooltip } from "../ui/Tooltip";
import { cn } from "../ui/utils";
import { LogoMark } from "./LogoMark";

interface NavItem {
  to: string;
  labelKey: TranslationKey;
  icon: LucideIcon;
  end?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/", labelKey: "nav.playground", icon: MessageSquare, end: true },
  { to: "/documentos", labelKey: "nav.documentos", icon: FileText },
  { to: "/experimentos", labelKey: "nav.experimentos", icon: FlaskConical },
  { to: "/auditoria", labelKey: "nav.auditoria", icon: ShieldCheck },
  { to: "/trazas", labelKey: "nav.trazas", icon: Activity },
  { to: "/evaluacion", labelKey: "nav.evaluacion", icon: Gauge },
  { to: "/ajustes", labelKey: "nav.ajustes", icon: Settings },
];

interface NavRailProps {
  expanded: boolean;
  onToggle: () => void;
}

/** Left navigation rail: 64 px icons with tooltips, expands to 220 px (DESIGN §3). */
export function NavRail({ expanded, onToggle }: NavRailProps) {
  return (
    <nav
      aria-label={t("nav.primary")}
      className={cn(
        "flex h-full shrink-0 flex-col border-r border-border bg-surface",
        expanded ? "w-[220px]" : "w-16",
      )}
    >
      <div className="flex h-14 items-center justify-center border-b border-border">
        <LogoMark size={28} />
      </div>
      <ul className="flex flex-1 flex-col gap-1 p-2">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const link = (
            <NavLink
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cn(
                  "relative flex h-10 items-center gap-3 rounded-[var(--radius-sm)] px-2 text-muted transition-colors hover:bg-surface-2 hover:text-fg",
                  isActive && "bg-accent-soft text-accent",
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive ? (
                    <span className="absolute left-0 top-1/2 h-6 w-[3px] -translate-y-1/2 rounded-r bg-accent" />
                  ) : null}
                  <Icon size={20} strokeWidth={1.5} aria-hidden="true" />
                  <span className={cn("truncate text-sm", !expanded && "sr-only")}>
                    {t(item.labelKey)}
                  </span>
                </>
              )}
            </NavLink>
          );
          return (
            <li key={item.to}>
              {expanded ? link : <Tooltip label={t(item.labelKey)} side="right">{link}</Tooltip>}
            </li>
          );
        })}
      </ul>
      <div className="border-t border-border p-2">
        <Tooltip label={expanded ? t("nav.collapse") : t("nav.expand")} side="right">
          <button
            type="button"
            onClick={onToggle}
            aria-label={expanded ? t("nav.collapse") : t("nav.expand")}
            className="flex h-9 w-full items-center justify-center rounded-[var(--radius-sm)] text-muted hover:bg-surface-2 hover:text-fg"
          >
            {expanded ? (
              <ChevronsLeft size={18} aria-hidden="true" />
            ) : (
              <ChevronsRight size={18} aria-hidden="true" />
            )}
          </button>
        </Tooltip>
      </div>
    </nav>
  );
}
