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

const PRIMARY_ITEM_COUNT = 3;

interface NavRailProps {
  expanded: boolean;
  onToggle: () => void;
}

function NavItemRow({ item, expanded }: { item: NavItem; expanded: boolean }) {
  const Icon = item.icon;
  const link = (
    <NavLink
      to={item.to}
      end={item.end}
      className={({ isActive }) =>
        cn(
          "relative flex h-11 items-center rounded-[var(--radius-sm)] text-muted transition-colors",
          expanded ? "w-full px-0" : "w-full justify-center",
          isActive && "text-accent",
        )
      }
    >
      {({ isActive }) => (
        <>
          {isActive ? (
            <span
              data-testid="nav-active-bar"
              aria-hidden="true"
              className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r bg-accent"
            />
          ) : null}
          <span
            data-testid={isActive ? "nav-active-icon" : undefined}
            className={cn(
              "flex h-10 w-10 shrink-0 items-center justify-center rounded-[8px] transition-colors",
              expanded ? "ml-0" : "mx-auto",
              isActive ? "bg-accent-soft text-accent" : "group-hover:bg-surface-2",
            )}
          >
            <Icon size={20} strokeWidth={1.5} aria-hidden="true" />
          </span>
          <span className={cn("truncate text-sm", expanded ? "ml-2" : "sr-only")}>
            {t(item.labelKey)}
          </span>
        </>
      )}
    </NavLink>
  );
  return (
    <li className="group">
      {expanded ? link : <Tooltip label={t(item.labelKey)} side="right">{link}</Tooltip>}
    </li>
  );
}

/** Left navigation rail: 64 px icons with tooltips, expands to 220 px (DESIGN §10). */
export function NavRail({ expanded, onToggle }: NavRailProps) {
  const primary = NAV_ITEMS.slice(0, PRIMARY_ITEM_COUNT);
  const tail = NAV_ITEMS.slice(PRIMARY_ITEM_COUNT);
  return (
    <nav
      aria-label={t("nav.primary")}
      className={cn(
        "flex h-full shrink-0 flex-col border-r border-border bg-surface",
        expanded ? "w-[220px]" : "w-16",
      )}
    >
      <ul className="flex flex-1 flex-col gap-1 p-2">
        {primary.map((item) => (
          <NavItemRow key={item.to} item={item} expanded={expanded} />
        ))}
        <li
          role="presentation"
          aria-hidden="true"
          data-testid="nav-divider"
          className="mx-1 my-1 border-t border-border"
        />
        {tail.map((item) => (
          <NavItemRow key={item.to} item={item} expanded={expanded} />
        ))}
      </ul>
      <div className="flex justify-center p-2">
        <Tooltip label={expanded ? t("nav.collapse") : t("nav.expand")} side="right">
          <button
            type="button"
            onClick={onToggle}
            aria-label={expanded ? t("nav.collapse") : t("nav.expand")}
            className="flex h-9 w-9 items-center justify-center rounded-[var(--radius-sm)] text-muted hover:bg-surface-2 hover:text-fg"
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
