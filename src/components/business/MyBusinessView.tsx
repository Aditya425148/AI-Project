"use client";

import { useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  deleteBusinessProfile,
  setActiveBusinessProfile,
  useBusinessStore,
} from "@/lib/businessStore";
import { BusinessOverviewSection } from "./BusinessOverviewSection";
import { RegulatoryDnaSection } from "./RegulatoryDnaSection";
import { VersionHistorySection } from "./VersionHistorySection";
import { ConsentSharingSection } from "./ConsentSharingSection";
import { BusinessOnboardingWizard } from "./BusinessOnboardingWizard";

export function MyBusinessView() {
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const { profiles, activeProfileId } = useBusinessStore();
  const [creatingProfile, setCreatingProfile] = useState(false);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);

  const activeProfile =
    profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null;

  if (!activeProfile || creatingProfile) {
    return (
      <BusinessOnboardingWizard
        hasExistingProfiles={profiles.length > 0}
        onCancel={() => setCreatingProfile(false)}
        onCreated={() => {
          setCreatingProfile(false);
          setConfirmDeleteOpen(false);
        }}
      />
    );
  }

  const activeBusinessName =
    activeProfile.genes["dna.identity.business_name"]?.value ??
    tBusiness("overview.unknownValue");

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <div className="space-y-3.5 border-b border-edge pb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <Link
              href="/"
              className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
            >
              {tCommon("actions.backToHome")}
            </Link>
            <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink">
              {tBusiness("pageTitle")}
            </h1>
            <p className="mt-1 text-sm text-ink-secondary">
              {tBusiness("pageSubtitle")}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setConfirmDeleteOpen(false);
                setCreatingProfile(true);
              }}
              className="rounded-md bg-btn-solid px-3.5 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              + {tBusiness("profileBar.createProfileButton")}
            </button>
            <button
              type="button"
              onClick={() => setConfirmDeleteOpen((prev) => !prev)}
              className="rounded-md border border-edge bg-card px-3 py-2 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
            >
              {tBusiness("profileBar.deleteProfileButton")}
            </button>
          </div>
        </div>

        {profiles.length > 1 && (
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-edge bg-card px-4 py-2.5">
            <label
              htmlFor="business-profile-switcher"
              className="text-xs font-medium text-ink-secondary"
            >
              {tBusiness("profileBar.activeProfileLabel")}
            </label>
            <select
              id="business-profile-switcher"
              value={activeProfile.id}
              onChange={(event) => {
                setConfirmDeleteOpen(false);
                setActiveBusinessProfile(event.target.value);
              }}
              className="rounded border border-edge bg-canvas px-2.5 py-1 text-xs font-medium text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            >
              {profiles.map((prof) => {
                const name =
                  prof.genes["dna.identity.business_name"]?.value ??
                  tBusiness("overview.unknownValue");
                return (
                  <option key={prof.id} value={prof.id}>
                    {name} (v{prof.current_version})
                  </option>
                );
              })}
            </select>
            <span className="text-[11px] text-ink-muted">
              {tBusiness("profileBar.profileCount", { count: profiles.length })}
            </span>
          </div>
        )}

        {confirmDeleteOpen && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-edge bg-canvas-muted px-4 py-2.5">
            <span className="text-xs text-ink">
              {tBusiness("profileBar.confirmDeleteProfile", {
                name: activeBusinessName,
              })}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  deleteBusinessProfile(activeProfile.id);
                  setConfirmDeleteOpen(false);
                }}
                className="rounded bg-btn-solid px-3 py-1 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
              >
                {tBusiness("profileBar.confirmDeleteButton")}
              </button>
              <button
                type="button"
                onClick={() => setConfirmDeleteOpen(false)}
                className="rounded border border-edge bg-card px-3 py-1 text-xs font-medium text-ink-secondary hover:text-ink"
              >
                {tCommon("actions.cancel")}
              </button>
            </div>
          </div>
        )}

        <nav
          aria-label={tBusiness("pageTitle")}
          className="flex flex-wrap items-center gap-4 text-xs"
        >
          <a
            href="#section-overview"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tBusiness("sectionJump.overview")}
          </a>
          <a
            href="#section-regulatory-dna"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tBusiness("sectionJump.regulatoryDna")}
          </a>
          <a
            href="#section-version-history"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tBusiness("sectionJump.versionHistory")}
          </a>
          <a
            href="#section-consent"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tBusiness("sectionJump.consent")}
          </a>
        </nav>
      </div>

      <div className="space-y-12">
        <BusinessOverviewSection profile={activeProfile} />
        <RegulatoryDnaSection
          key={activeProfile.id}
          profile={activeProfile}
        />
        <VersionHistorySection
          key={`versions-${activeProfile.id}`}
          profile={activeProfile}
        />
        <ConsentSharingSection profile={activeProfile} />
      </div>
    </div>
  );
}
