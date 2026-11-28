import { useEffect, useState } from "react";
import { Outlet } from "react-router";

import { useReady } from "../../api/hooks";
import { OfflineBanner } from "../ui/OfflineBanner";
import { CommandPalette } from "./CommandPalette";
import { NavRail } from "./NavRail";
import { TopBar } from "./TopBar";
import { useTheme } from "./ThemeToggle";

const NAV_EXPANDED_KEY = "nav.expanded";

function initialNavExpanded(): boolean {
  try {
    return window.localStorage.getItem(NAV_EXPANDED_KEY) === "true";
  } catch {
    return false;
  }
}

function persistNavExpanded(expanded: boolean): void {
  try {
    window.localStorage.setItem(NAV_EXPANDED_KEY, String(expanded));
  } catch {
    // storage can be unavailable in private windows; the rail still toggles
  }
}

/** App shell: full-width top bar above the nav rail and routed content (DESIGN §10). */
export function AppShell() {
  const { theme, toggle } = useTheme();
  const ready = useReady();
  const [expanded, setExpanded] = useState(initialNavExpanded);
  const [paletteOpen, setPaletteOpen] = useState(false);

  function toggleNav() {
    setExpanded((current) => {
      const next = !current;
      persistNavExpanded(next);
      return next;
    });
  }

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((current) => !current);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <div className="flex h-full flex-col bg-bg">
      <TopBar theme={theme} onToggleTheme={toggle} onOpenPalette={() => setPaletteOpen(true)} />
      <div className="flex min-h-0 flex-1">
        <NavRail expanded={expanded} onToggle={toggleNav} />
        <div className="flex min-w-0 flex-1 flex-col">
          {ready.data && !ready.data.ready ? (
            <div className="px-4 pt-3">
              <OfflineBanner />
            </div>
          ) : null}
          <CommandPalette
            open={paletteOpen}
            onOpenChange={setPaletteOpen}
            onToggleTheme={toggle}
          />
          <main className="min-h-0 flex-1 overflow-y-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
