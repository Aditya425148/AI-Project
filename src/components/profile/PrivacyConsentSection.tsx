"use client";

import { useTranslations } from "next-intl";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import type { UserAccountState } from "@/config/userProfile";
import { ConsentSharingSection } from "@/components/business/ConsentSharingSection";

interface PrivacyConsentSectionProps {
  accountState: UserAccountState;
  activeProfile: BusinessProfileRecord | null;
}

export function PrivacyConsentSection({
  accountState,
  activeProfile,
}: PrivacyConsentSectionProps) {
  const tProfile = useTranslations("profile");
  const tBusiness = useTranslations("myBusiness");

  function handleExportPersonalJson() {
    const payload = {
      exported_at: new Date().toISOString(),
      personal_profile: {
        ...accountState.personal,
        avatar_data_url: accountState.personal.avatar_data_url
          ? "[OMITTED_BINARY_AVATAR]"
          : null,
      },
      preferences: accountState.preferences,
      notifications: accountState.notifications,
    };

    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = window.document.createElement("a");
    link.href = url;
    link.download = "samvay-personal-profile.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section
      id="section-privacy"
      aria-labelledby="privacy-heading"
      className="space-y-6"
    >
      <h2
        id="privacy-heading"
        className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
      >
        {tProfile("privacy.heading")}
      </h2>

      {/* Personal Information Management */}
      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-sm font-semibold text-ink">
            {tProfile("privacy.personalDataTitle")}
          </h3>
          <p className="mt-1 text-xs text-ink-secondary">
            {tProfile("privacy.personalDataDesc")}
          </p>
        </div>

        <button
          type="button"
          onClick={handleExportPersonalJson}
          className="w-fit shrink-0 rounded-md border border-edge-strong bg-canvas px-3.5 py-2 text-xs font-medium text-ink hover:bg-canvas-muted"
        >
          {tProfile("privacy.exportPersonalButton")}
        </button>
      </div>

      {/* Reused Business Consent Sharing & Revocation without duplicating consent records */}
      {activeProfile && <ConsentSharingSection profile={activeProfile} />}

      {/* Consent History Summary */}
      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-3">
        <h3 className="text-sm font-semibold text-ink">
          {tProfile("privacy.historyTitle")}
        </h3>

        {!activeProfile || activeProfile.consents.length === 0 ? (
          <p className="text-xs text-ink-muted">
            {tProfile("privacy.historyEmpty")}
          </p>
        ) : (
          <ul className="divide-y divide-canvas-muted">
            {activeProfile.consents.map((consent) => (
              <li
                key={consent.id}
                className="flex flex-col gap-1 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <span className="font-medium text-ink">
                    {tBusiness(
                      `consent.authorizedTargets.${consent.authorized_access_key}`
                    )}
                  </span>
                  <span className="ml-2 text-ink-secondary">
                    — {consent.custom_scope ?? tBusiness(`consent.scopes.${consent.scope_key}`)}
                  </span>
                </div>
                <span className="font-mono text-[11px] text-ink-muted">
                  {consent.revoked_at
                    ? tProfile("privacy.consentRevokedState", {
                        date: consent.revoked_at.slice(0, 10),
                      })
                    : tProfile("privacy.consentActiveState", {
                        date: consent.expires_at,
                      })}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Data Retention */}
      <div className="rounded-lg border border-edge bg-canvas p-5">
        <h3 className="text-xs font-semibold text-ink">
          {tProfile("privacy.retentionTitle")}
        </h3>
        <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">
          {tProfile("privacy.retentionDesc")}
        </p>
      </div>
    </section>
  );
}
