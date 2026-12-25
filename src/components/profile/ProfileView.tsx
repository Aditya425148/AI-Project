"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { useBusinessStore } from "@/lib/businessStore";
import { useUserProfileStore } from "@/lib/userProfileStore";
import { PersonalProfileSection } from "./PersonalProfileSection";
import { BusinessAssociationSection } from "./BusinessAssociationSection";
import { AccountSecuritySection } from "./AccountSecuritySection";
import { LanguagePreferencesSection } from "./LanguagePreferencesSection";
import { PrivacyConsentSection } from "./PrivacyConsentSection";
import { NotificationSettingsSection } from "./NotificationSettingsSection";

export function ProfileView() {
  const tProfile = useTranslations("profile");
  const tCommon = useTranslations("common");

  const userAccount = useUserProfileStore();
  const { profiles, activeProfileId } = useBusinessStore();

  const activeProfile =
    profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null;

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <div className="space-y-3 border-b border-edge pb-4">
        <div>
          <Link
            href="/"
            className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
          >
            {tCommon("actions.backToHome")}
          </Link>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink">
            {tProfile("pageTitle")}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            {tProfile("pageSubtitle")}
          </p>
        </div>

        <nav
          aria-label={tProfile("pageTitle")}
          className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs"
        >
          <a
            href="#section-personal"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tProfile("sectionJump.personal")}
          </a>
          <a
            href="#section-businesses"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tProfile("sectionJump.businesses")}
          </a>
          <a
            href="#section-security"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tProfile("sectionJump.security")}
          </a>
          <a
            href="#section-preferences"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tProfile("sectionJump.preferences")}
          </a>
          <a
            href="#section-privacy"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tProfile("sectionJump.privacy")}
          </a>
          <a
            href="#section-notifications"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tProfile("sectionJump.notifications")}
          </a>
        </nav>
      </div>

      <PersonalProfileSection personal={userAccount.personal} />

      <BusinessAssociationSection
        profiles={profiles}
        activeProfileId={activeProfileId}
      />

      <AccountSecuritySection security={userAccount.security} />

      <LanguagePreferencesSection preferences={userAccount.preferences} />

      <PrivacyConsentSection
        accountState={userAccount}
        activeProfile={activeProfile}
      />

      <NotificationSettingsSection notifications={userAccount.notifications} />
    </div>
  );
}
