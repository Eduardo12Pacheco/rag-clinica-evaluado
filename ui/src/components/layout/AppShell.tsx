import { useState } from "react";
import { Outlet } from "react-router";

import { useReady } from "../../api/hooks";
import { OfflineBanner } from "../ui/OfflineBanner";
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

  return (
    <div className="flex h-full bg-bg">
      <NavRail expanded={expanded} onToggle={() => setExpanded((value) => !value)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar theme={theme} onToggleTheme={toggle} />
        {ready.data && !ready.data.ready ? (
          <div className="px-4 pt-3">
            <OfflineBanner />
          </div>
        ) : null}
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
