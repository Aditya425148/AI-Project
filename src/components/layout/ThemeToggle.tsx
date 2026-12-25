"use client";

import { useTranslations } from "next-intl";
import { useTheme } from "@/components/providers/ThemeProvider";

export function ThemeToggle() {
  const tNav = useTranslations("navigation");
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  const actionLabel = isDark
    ? tNav("theme.switchToLight")
    : tNav("theme.switchToDark");

  return (
    <button
      type="button"
      onClick={(event) => toggleTheme(event)}
      aria-pressed={isDark}
      aria-label={actionLabel}
      title={actionLabel}
      className="flex h-9 w-9 items-center justify-center rounded-lg border border-edge bg-card/90 text-ink transition-colors hover:border-edge-strong hover:bg-canvas-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
    >
      {isDark ? (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2" />
          <path d="M12 20v2" />
          <path d="m4.93 4.93 1.41 1.41" />
          <path d="m17.66 17.66 1.41 1.41" />
          <path d="M2 12h2" />
          <path d="M20 12h2" />
          <path d="m6.34 17.66-1.41 1.41" />
          <path d="m19.07 4.93-1.41 1.41" />
        </svg>
      ) : (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <path d="M20.354 15.354A9 9 0 0 1 8.646 3.646 9.003 9.003 0 0 0 12 21a9.003 9.003 0 0 0 8.354-5.646Z" />
        </svg>
      )}
    </button>
  );
}
