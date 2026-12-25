"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import { useLocaleSwitcher } from "@/components/providers/LocaleProvider";
import type { UserPreferences } from "@/config/userProfile";
import { SUPPORTED_LOCALES, type AppLocale } from "@/i18n/types";
import { updateUserPreferences } from "@/lib/userProfileStore";

interface LanguagePreferencesSectionProps {
  preferences: UserPreferences;
}

export function LanguagePreferencesSection({
  preferences,
}: LanguagePreferencesSectionProps) {
  const tProfile = useTranslations("profile");
  const tNav = useTranslations("navigation");
  const { locale, setLocale } = useLocaleSwitcher();
  const [savedNotice, setSavedNotice] = useState(false);

  function updateToggle(patch: Partial<UserPreferences>) {
    updateUserPreferences(patch);
    setSavedNotice(true);
  }

  return (
    <section
      id="section-preferences"
      aria-labelledby="preferences-heading"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="preferences-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tProfile("preferences.heading")}
        </h2>
        {savedNotice && (
          <span className="text-xs font-medium text-status-success-ink">
            {tProfile("preferences.savedNotice")}
          </span>
        )}
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-6">
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
          <div>
            <p className="text-xs font-medium text-ink-secondary">
              {tProfile("preferences.activeLanguageLabel")}
            </p>
            <div className="mt-2 inline-flex items-center rounded-md border border-edge bg-canvas p-0.5">
              {SUPPORTED_LOCALES.map((loc) => {
                const active = locale === loc;
                return (
                  <button
                    key={loc}
                    type="button"
                    aria-pressed={active}
                    onClick={() => {
                      setLocale(loc);
                      updateToggle({ default_locale: loc });
                    }}
                    className={`rounded px-3 py-1.5 text-xs font-medium transition-colors ${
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
            <p className="mt-1.5 text-[11px] text-ink-muted">
              {tProfile("preferences.activeLanguageHelp")}
            </p>
          </div>

          <div>
            <label className="block text-xs font-medium text-ink-secondary">
              {tProfile("preferences.defaultLanguageLabel")}
            </label>
            <select
              value={preferences.default_locale}
              onChange={(e) => {
                const next = e.target.value as AppLocale;
                updateToggle({ default_locale: next });
                setLocale(next);
              }}
              className="mt-2 w-full rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            >
              {SUPPORTED_LOCALES.map((loc) => (
                <option key={loc} value={loc}>
                  {tNav(`language.${loc}`)}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="border-t border-canvas-muted pt-5 space-y-3">
          <h3 className="text-xs font-semibold text-ink">
            {tProfile("preferences.voiceHeading")}
          </h3>

          <label className="flex cursor-pointer items-center gap-3 text-xs text-ink">
            <input
              type="checkbox"
              checked={preferences.voice_input_enabled}
              onChange={(e) =>
                updateToggle({ voice_input_enabled: e.target.checked })
              }
              className="h-3.5 w-3.5 accent-accent"
            />
            <span>{tProfile("preferences.voiceInputLabel")}</span>
          </label>

          <label className="flex cursor-pointer items-center gap-3 text-xs text-ink">
            <input
              type="checkbox"
              checked={preferences.voice_auto_detect_language}
              onChange={(e) =>
                updateToggle({ voice_auto_detect_language: e.target.checked })
              }
              className="h-3.5 w-3.5 accent-accent"
            />
            <span>{tProfile("preferences.voiceAutoDetectLabel")}</span>
          </label>

          <label className="flex cursor-pointer items-center gap-3 text-xs text-ink">
            <input
              type="checkbox"
              checked={preferences.accessibility_high_contrast}
              onChange={(e) =>
                updateToggle({ accessibility_high_contrast: e.target.checked })
              }
              className="h-3.5 w-3.5 accent-accent"
            />
            <span>{tProfile("preferences.highContrastLabel")}</span>
          </label>

          <label className="flex cursor-pointer items-center gap-3 text-xs text-ink">
            <input
              type="checkbox"
              checked={preferences.accessibility_reduced_motion}
              onChange={(e) =>
                updateToggle({ accessibility_reduced_motion: e.target.checked })
              }
              className="h-3.5 w-3.5 accent-accent"
            />
            <span>{tProfile("preferences.reducedMotionLabel")}</span>
          </label>

          <label className="flex cursor-pointer items-center gap-3 text-xs text-ink">
            <input
              type="checkbox"
              checked={preferences.accessibility_large_text}
              onChange={(e) =>
                updateToggle({ accessibility_large_text: e.target.checked })
              }
              className="h-3.5 w-3.5 accent-accent"
            />
            <span>{tProfile("preferences.largeTextLabel")}</span>
          </label>
        </div>
      </div>
    </section>
  );
}
