import { useEffect, useState } from "react";
import { Outlet } from "react-router";

import { useReady } from "../../api/hooks";
import { OfflineBanner } from "../ui/OfflineBanner";
import { CommandPalette } from "./CommandPalette";
import { NavRail } from "./NavRail";
import { TopBar } from "./TopBar";
import { useTheme } from "./ThemeToggle";

/** App shell: nav rail + top bar + routed content (DESIGN §3). */
export function AppShell() {
  const { theme, toggle } = useTheme();
  const ready = useReady();
  const [expanded, setExpanded] = useState(
    () => typeof window !== "undefined" && window.innerWidth >= 1440,
  );
  const [paletteOpen, setPaletteOpen] = useState(false);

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
    <div className="flex h-full bg-bg">
      <NavRail expanded={expanded} onToggle={() => setExpanded((value) => !value)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar theme={theme} onToggleTheme={toggle} onOpenPalette={() => setPaletteOpen(true)} />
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
  );
}
