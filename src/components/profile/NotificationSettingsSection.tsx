"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import type { UserNotificationPreferences } from "@/config/userProfile";
import { updateNotificationPreferences } from "@/lib/userProfileStore";

const NOTIFICATION_SETTING_KEYS: readonly (keyof UserNotificationPreferences)[] =
  [
    "agent_updates",
    "missing_documents",
    "regulatory_updates",
    "business_profile_changes",
    "audit_reports",
    "system_notifications",
  ] as const;

interface NotificationSettingsSectionProps {
  notifications: UserNotificationPreferences;
}

export function NotificationSettingsSection({
  notifications,
}: NotificationSettingsSectionProps) {
  const tProfile = useTranslations("profile");
  const [savedNotice, setSavedNotice] = useState(false);

  return (
    <section
      id="section-notifications"
      aria-labelledby="notif-settings-heading"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="notif-settings-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            {tProfile("notifications.heading")}
          </h2>
          <p className="mt-1 text-xs text-ink-secondary">
            {tProfile("notifications.subtitle")}
          </p>
        </div>

        {savedNotice && (
          <span className="text-xs font-medium text-status-success-ink">
            {tProfile("preferences.savedNotice")}
          </span>
        )}
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-4">
        <p className="rounded border border-edge bg-canvas px-3.5 py-2 text-xs text-ink-secondary">
          {tProfile("notifications.channelsNote")}
        </p>

        <div className="divide-y divide-canvas-muted">
          {NOTIFICATION_SETTING_KEYS.map((key) => (
            <label
              key={key}
              className="flex cursor-pointer items-start justify-between gap-4 py-3 first:pt-1 last:pb-1"
            >
              <div>
                <p className="text-xs font-medium text-ink">
                  {tProfile(`notifications.items.${key}.label`)}
                </p>
                <p className="mt-0.5 text-xs text-ink-secondary">
                  {tProfile(`notifications.items.${key}.description`)}
                </p>
              </div>
              <input
                type="checkbox"
                checked={notifications[key]}
                onChange={(e) => {
                  updateNotificationPreferences({ [key]: e.target.checked });
                  setSavedNotice(true);
                }}
                className="mt-1 h-4 w-4 shrink-0 accent-accent"
              />
            </label>
          ))}
        </div>
      </div>
    </section>
  );
}
