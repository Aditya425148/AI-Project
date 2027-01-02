"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type MouseEvent as ReactMouseEvent,
  type ReactNode,
} from "react";
import { flushSync } from "react-dom";
import {
  applyThemeToDocument,
  getClientThemeSnapshot,
  getServerThemeSnapshot,
  persistThemeSelection,
  subscribeToTheme,
  type AppTheme,
} from "@/lib/themeStore";

interface ThemeOrigin {
  x: number;
  y: number;
}

interface ThemeContextValue {
  theme: AppTheme;
  isTransitioning: boolean;
  setTheme: (nextTheme: AppTheme, origin?: ThemeOrigin) => void;
  toggleTheme: (
    eventOrOrigin?: ReactMouseEvent<HTMLElement> | ThemeOrigin
  ) => void;
}

interface FallbackInkState {
  id: number;
  targetTheme: AppTheme;
  stage: "spread" | "fade";
}

interface ViewTransitionLike {
  ready: Promise<void>;
  finished: Promise<void>;
  skipTransition: () => void;
}

type DocumentWithViewTransition = Document & {
  startViewTransition?: (callback: () => void | Promise<void>) => ViewTransitionLike;
};

const INK_TRANSITION_MS = 850;
const USER_PROFILE_STORAGE_KEY = "samvay.userProfile.v1";

const ThemeContext = createContext<ThemeContextValue | undefined>(undefined);

function isReducedMotionPreferred(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return true;
  }
  try {
    const raw = window.localStorage.getItem(USER_PROFILE_STORAGE_KEY);
    if (!raw) return false;
    const parsed = JSON.parse(raw) as {
      preferences?: { accessibility_reduced_motion?: boolean };
    };
    return parsed?.preferences?.accessibility_reduced_motion === true;
  } catch {
    return false;
  }
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const theme = useSyncExternalStore(
    subscribeToTheme,
    getClientThemeSnapshot,
    getServerThemeSnapshot
  );

  const [isTransitioning, setIsTransitioning] = useState(false);
  const [fallbackInk, setFallbackInk] = useState<FallbackInkState | null>(null);

  const activeTransitionRef = useRef<ViewTransitionLike | null>(null);
  const fallbackTimersRef = useRef<number[]>([]);

  useEffect(() => {
    applyThemeToDocument(theme);
  }, [theme]);

  useEffect(() => {
    return () => {
      for (const id of fallbackTimersRef.current) {
        window.clearTimeout(id);
      }
      fallbackTimersRef.current = [];
    };
  }, []);

  const clearFallbackTimers = useCallback(() => {
    for (const id of fallbackTimersRef.current) {
      window.clearTimeout(id);
    }
    fallbackTimersRef.current = [];
  }, []);

  const setTheme = useCallback(
    (nextTheme: AppTheme, explicitOrigin?: ThemeOrigin) => {
      if (nextTheme === theme) return;

      const root = document.documentElement;
      void explicitOrigin;

      if (isReducedMotionPreferred()) {
        activeTransitionRef.current?.skipTransition();
        clearFallbackTimers();
        setFallbackInk(null);
        setIsTransitioning(false);
        applyThemeToDocument(nextTheme);
        persistThemeSelection(nextTheme);
        return;
      }

      const doc = document as DocumentWithViewTransition;

      if (typeof doc.startViewTransition === "function") {
        activeTransitionRef.current?.skipTransition();
        clearFallbackTimers();
        setFallbackInk(null);

        root.classList.add("theme-ink-transition");
        setIsTransitioning(true);

        const transition = doc.startViewTransition(() => {
          flushSync(() => {
            applyThemeToDocument(nextTheme);
            persistThemeSelection(nextTheme);
          });
        });

        activeTransitionRef.current = transition;

        transition.finished
          .catch(() => {
            // Cancelled or skipped by a newer transition.
          })
          .finally(() => {
            if (activeTransitionRef.current === transition) {
              activeTransitionRef.current = null;
              root.classList.remove("theme-ink-transition");
              setIsTransitioning(false);
            }
          });
        return;
      }

      // Soft organic cloud dissolve fallback for browsers without View Transitions.
      clearFallbackTimers();
      setIsTransitioning(true);
      const transitionId = Date.now();

      root.classList.add("theme-smooth-fallback");
      setFallbackInk({
        id: transitionId,
        targetTheme: nextTheme,
        stage: "spread",
      });

      const applyTimer = window.setTimeout(() => {
        applyThemeToDocument(nextTheme);
        persistThemeSelection(nextTheme);
      }, 360);

      const fadeTimer = window.setTimeout(() => {
        setFallbackInk((prev) =>
          prev && prev.id === transitionId ? { ...prev, stage: "fade" } : prev
        );
      }, 540);

      const doneTimer = window.setTimeout(() => {
        setFallbackInk((prev) =>
          prev && prev.id === transitionId ? null : prev
        );
        root.classList.remove("theme-smooth-fallback");
        setIsTransitioning(false);
      }, INK_TRANSITION_MS);

      fallbackTimersRef.current = [applyTimer, fadeTimer, doneTimer];
    },
    [clearFallbackTimers, theme]
  );

  const toggleTheme = useCallback(
    (eventOrOrigin?: ReactMouseEvent<HTMLElement> | ThemeOrigin) => {
      void eventOrOrigin;
      const nextTheme: AppTheme = theme === "dark" ? "light" : "dark";
      setTheme(nextTheme);
    },
    [setTheme, theme]
  );

  return (
    <ThemeContext.Provider
      value={{ theme, isTransitioning, setTheme, toggleTheme }}
    >
      {children}

      {fallbackInk && (
        <div
          key={fallbackInk.id}
          aria-hidden="true"
          className={`theme-ink-fallback-overlay pointer-events-none fixed inset-0 z-[9999] ${
            fallbackInk.stage === "fade" ? "opacity-0" : "opacity-100"
          }`}
          style={{
            ["--theme-transition-color" as string]:
              fallbackInk.targetTheme === "dark" ? "#151515" : "#f8f7f3",
          }}
        >
          <span className="theme-cloud-transition-shape" />
          <span className="theme-cloud-transition-shape" />
        </div>
      )}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return context;
}
