import { Moon, Sun } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Tooltip } from "../ui/Tooltip";

export type Theme = "light" | "dark";

function readTheme(): Theme {
  if (typeof document === "undefined") {
    return "light";
  }
  return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
}

/** Theme state persisted to localStorage; `theme-init.js` applies it before paint. */
export function useTheme() {
  const [theme, setTheme] = useState<Theme>(readTheme);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      window.localStorage.setItem("theme", theme);
    } catch {
      // Private-mode storage failures must not break the toggle.
    }
  }, [theme]);

  const toggle = useCallback(() => {
    setTheme((current) => (current === "dark" ? "light" : "dark"));
  }, []);

  return { theme, setTheme, toggle };
}

interface ThemeToggleProps {
  theme: Theme;
  onToggle: () => void;
  lightLabel: string;
  darkLabel: string;
  label: string;
}

/** Top-bar theme toggle (DESIGN §3). */
export function ThemeToggle({ theme, onToggle, lightLabel, darkLabel, label }: ThemeToggleProps) {
  return (
    <Tooltip label={label}>
      <button
        type="button"
        onClick={onToggle}
        aria-label={label}
        className="inline-flex h-9 w-9 items-center justify-center rounded-[var(--radius-sm)] text-muted hover:bg-surface-2 hover:text-fg"
      >
        {theme === "dark" ? (
          <Sun size={18} aria-hidden="true" data-testid="theme-sun" aria-label={lightLabel} />
        ) : (
          <Moon size={18} aria-hidden="true" data-testid="theme-moon" aria-label={darkLabel} />
        )}
      </button>
    </Tooltip>
  );
}
