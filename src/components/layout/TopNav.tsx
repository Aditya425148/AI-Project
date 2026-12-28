"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { PROFILE_MENU_OPTIONS } from "@/config/navigation";
import { useLocaleSwitcher } from "@/components/providers/LocaleProvider";
import { SUPPORTED_LOCALES } from "@/i18n/types";
import { getInitialsFromName } from "@/lib/userProfileStore";
import { api, Bell, useLive } from "@/lib/live";
import { SamvayLogo } from "./SamvayLogo";
import { ThemeToggle } from "./ThemeToggle";

interface TopNavProps {
  sidebarCollapsed: boolean;
  mobileSidebarOpen: boolean;
  onToggleDesktopSidebar: () => void;
  onToggleMobileSidebar: () => void;
}

export function TopNav({
  sidebarCollapsed,
  mobileSidebarOpen,
  onToggleDesktopSidebar,
  onToggleMobileSidebar,
}: TopNavProps) {
  const tNav = useTranslations("navigation");
  const tCommon = useTranslations("common");
  const { locale, setLocale } = useLocaleSwitcher();
  const { session } = useLive();
  const displayName = session.profile.name || session.login;
  const displayEmail = session.businesses.find(
    (b) => b.id === session.business,
  )?.label;
  const displayInitials = getInitialsFromName(displayName);
  const avatarDataUrl = null;
  const [profileOpen, setProfileOpen] = useState(false);
  const [profileNotice, setProfileNotice] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleOutsidePointerDown(event: PointerEvent) {
      const target = event.target as Node;
      if (profileRef.current && !profileRef.current.contains(target)) {
        setProfileOpen(false);
        setProfileNotice(false);
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setProfileOpen(false);
        setProfileNotice(false);
      }
    }

    document.addEventListener("pointerdown", handleOutsidePointerDown);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("pointerdown", handleOutsidePointerDown);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  const handleHamburgerClick = () => {
    setProfileOpen(false);
    setProfileNotice(false);
    if (
      typeof window !== "undefined" &&
      window.matchMedia("(min-width: 1024px)").matches
    ) {
      onToggleDesktopSidebar();
    } else {
      onToggleMobileSidebar();
    }
  };

  return (
    <header className="sticky top-0 z-30">
      <div className="mx-auto flex h-16 items-center justify-between gap-3 px-3 sm:px-5">
        {/* LEFT — Brand identity + sidebar collapse/expand trigger */}
        <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
          <Link
            href="/"
            aria-label={tCommon("brand.name")}
            title={sidebarCollapsed ? tCommon("brand.name") : undefined}
            className="flex min-w-0 items-center gap-2.5 text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-lg"
          >
            <SamvayLogo size={32} />
            <div className={sidebarCollapsed ? "hidden" : "min-w-0"}>
              <span className="block truncate text-sm font-semibold tracking-wider text-ink leading-tight">
                {tCommon("brand.name")}
              </span>
              <span className="hidden truncate text-[11px] leading-tight text-ink-muted sm:block">
                {tCommon("brand.tagline")}
              </span>
            </div>
          </Link>

          <button
            type="button"
            onClick={handleHamburgerClick}
            aria-expanded={!sidebarCollapsed || mobileSidebarOpen}
            aria-label={tNav("menuButtonLabel")}
            title={tNav("menuButtonLabel")}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-edge bg-card text-ink transition-colors hover:border-edge-strong hover:bg-canvas-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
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
              <path d="M8 5v14" />
              {sidebarCollapsed ? (
                <path d="m13 9 3 3-3 3" />
              ) : (
                <path d="m16 9-3 3 3 3" />
              )}
            </svg>
          </button>
        </div>

        {/* RIGHT — Notifications (bell), Theme toggle, Language selector, Circular initials avatar */}
        <div className="flex shrink-0 items-center gap-2">
          <Bell />
          <ThemeToggle />

          <div
            role="group"
            aria-label={tNav("language.label")}
            className="inline-flex items-center rounded-lg border border-edge bg-card p-0.5"
          >
            {SUPPORTED_LOCALES.map((loc) => {
              const active = locale === loc;
              return (
                <button
                  key={loc}
                  type="button"
                  onClick={() => setLocale(loc)}
                  aria-pressed={active}
                  className={`rounded-md px-2 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "bg-accent text-on-accent"
                      : "text-ink-secondary hover:text-ink"
                  }`}
                >
                  {tNav(`language.${loc}`)}
                </button>
              );
            })}
          </div>

          <div ref={profileRef} className="relative">
            <button
              type="button"
              onClick={() => {
                setProfileOpen((prev) => !prev);
                setProfileNotice(false);
              }}
              aria-expanded={profileOpen}
              aria-haspopup="menu"
              aria-label={tNav("profile.menuLabel")}
              title={displayName}
              className="flex h-9 w-9 items-center justify-center rounded-full border border-edge bg-card text-xs font-semibold text-ink transition-colors hover:border-edge-strong hover:bg-canvas-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {avatarDataUrl ? (
                <span
                  role="img"
                  aria-label={displayName}
                  className="inline-block h-full w-full rounded-full bg-cover bg-center"
                  style={{ backgroundImage: `url(${avatarDataUrl})` }}
                />
              ) : (
                <span>{displayInitials}</span>
              )}
            </button>

            {profileOpen && (
              <div
                role="menu"
                aria-label={tNav("profile.menuLabel")}
                className="absolute right-0 mt-2 w-64 rounded-xl border border-edge bg-card py-1.5 shadow-[var(--shadow-popover)]"
              >
                <div className="border-b border-edge px-3.5 py-2.5">
                  <p className="truncate text-xs font-semibold text-ink">
                    {displayName}
                  </p>
                  <p className="mt-0.5 truncate text-[11px] text-ink-muted">
                    {displayEmail}
                  </p>
                </div>

                <div className="py-1">
                  {PROFILE_MENU_OPTIONS.map((option) => {
                    const hrefMap: Record<string, string> = {
                      "my-profile": "/profile",
                      "business-profile": "/my-business",
                      "account-settings": "/profile#section-security",
                    };
                    const targetHref = hrefMap[option.id];

                    if (targetHref) {
                      return (
                        <Link
                          key={option.id}
                          href={targetHref}
                          role="menuitem"
                          onClick={() => {
                            setProfileOpen(false);
                            setProfileNotice(false);
                          }}
                          className="flex w-full items-center px-3.5 py-1.5 text-left text-xs text-ink-secondary transition-colors hover:bg-canvas hover:text-ink"
                        >
                          {tNav(`profile.options.${option.labelKey}`)}
                        </Link>
                      );
                    }

                    return (
                      <button
                        key={option.id}
                        type="button"
                        role="menuitem"
                        onClick={async () => {
                          await api("session", undefined, "DELETE");
                          location.reload();
                        }}
                        className="flex w-full items-center px-3.5 py-1.5 text-left text-xs text-ink-secondary transition-colors hover:bg-canvas hover:text-ink"
                      >
                        {tNav(`profile.options.${option.labelKey}`)}
                      </button>
                    );
                  })}
                </div>

                {profileNotice && (
                  <p className="border-t border-edge bg-canvas px-3.5 py-2 text-[11px] leading-relaxed text-ink-secondary">
                    {tNav("profile.placeholderNotice")}
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
