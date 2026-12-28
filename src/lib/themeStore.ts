export type AppTheme = "light" | "dark";

export const DEFAULT_THEME: AppTheme = "light";
export const THEME_STORAGE_KEY = "samvay.theme";
export const THEME_CHANGE_EVENT = "samvay-theme-change";

export function isSupportedTheme(value: string | null): value is AppTheme {
  return value === "light" || value === "dark";
}

/**
 * Inline script executed before React hydration to apply any persisted dark
 * theme immediately and prevent a light-mode flash on page load.
 */
export const THEME_INIT_SCRIPT = `(function(){try{var t=window.localStorage.getItem("${THEME_STORAGE_KEY}");if(t==="dark"){document.documentElement.classList.add("dark");document.documentElement.style.colorScheme="dark";}else{document.documentElement.classList.remove("dark");document.documentElement.style.colorScheme="light";}}catch(e){}})();`;

export function applyThemeToDocument(theme: AppTheme): void {
  if (typeof document === "undefined") return;
  const isDark = theme === "dark";
  document.documentElement.classList.toggle("dark", isDark);
  document.documentElement.style.colorScheme = isDark ? "dark" : "light";
}

export function subscribeToTheme(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(THEME_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(THEME_CHANGE_EVENT, callback);
  };
}

export function getClientThemeSnapshot(): AppTheme {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isSupportedTheme(stored) ? stored : DEFAULT_THEME;
  } catch {
    return DEFAULT_THEME;
  }
}

export function getServerThemeSnapshot(): AppTheme {
  return DEFAULT_THEME;
}

export function persistThemeSelection(theme: AppTheme): void {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Ignore storage write errors in restricted browsing contexts.
  }
  window.dispatchEvent(new Event(THEME_CHANGE_EVENT));
}
