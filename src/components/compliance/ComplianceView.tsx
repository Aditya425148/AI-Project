"use client";

import { useMemo } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { INITIAL_REQUIREMENTS } from "@/config/complianceReadiness";
import {
  setActiveBusinessProfile,
  useBusinessStore,
} from "@/lib/businessStore";
import {
  computeLiveAuditChecks,
  useComplianceStore,
} from "@/lib/complianceStore";
import { useAllDigitalTwinScenarios } from "@/lib/digitalTwinStore";
import { useDocumentsStore } from "@/lib/documentsStore";
import { ComplianceOverviewSection } from "./ComplianceOverviewSection";
import { UnifiedActionPlanSection } from "./UnifiedActionPlanSection";
import { RequirementTrackingSection } from "./RequirementTrackingSection";
import { MockApplicationDraftsSection } from "./MockApplicationDraftsSection";
import { EvidenceIndexSection } from "./EvidenceIndexSection";
import { IndependentAuditSection } from "./IndependentAuditSection";
import { ReadinessPackSection } from "./ReadinessPackSection";

export function ComplianceView() {
  const tComp = useTranslations("compliance");
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const { profiles, activeProfileId } = useBusinessStore();
  const { documents, conflicts } = useDocumentsStore();
  const { tasks, drafts } = useComplianceStore();
  const allScenarios = useAllDigitalTwinScenarios();

  const activeProfile =
    profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null;

  const activeProfileIdResolved =
    activeProfile?.id ?? "biz-sahyadri-naturals";

  const isSeededProfile = activeProfileIdResolved === "biz-sahyadri-naturals";

  const profileRequirements = useMemo(
    () => (isSeededProfile ? INITIAL_REQUIREMENTS : []),
    [isSeededProfile]
  );

  const profileTasks = useMemo(
    () => (isSeededProfile ? tasks : []),
    [isSeededProfile, tasks]
  );

  const profileDocs = useMemo(
    () => documents.filter((d) => d.profile_id === activeProfileIdResolved),
    [documents, activeProfileIdResolved]
  );

  const profileConflicts = useMemo(
    () => conflicts.filter((c) => c.profile_id === activeProfileIdResolved),
    [conflicts, activeProfileIdResolved]
  );

  const profileDrafts = useMemo(
    () => drafts.filter((d) => d.profile_id === activeProfileIdResolved),
    [drafts, activeProfileIdResolved]
  );

  const profileScenarios = useMemo(
    () => allScenarios.filter((s) => s.profile_id === activeProfileIdResolved),
    [allScenarios, activeProfileIdResolved]
  );

  const auditChecks = useMemo(
    () =>
      computeLiveAuditChecks(
        activeProfile,
        profileDocs,
        profileConflicts,
        profileTasks
      ),
    [activeProfile, profileDocs, profileConflicts, profileTasks]
  );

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
            {tComp("pageTitle")}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            {tComp("pageSubtitle")}
          </p>
        </div>

        <p className="rounded-md border border-edge bg-canvas-muted px-4 py-2.5 text-xs text-ink-secondary">
          {tComp("simulationDisclaimer")}
        </p>

        {profiles.length > 1 && activeProfile && (
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-edge bg-card px-4 py-2.5">
            <label
              htmlFor="comp-profile-switcher"
              className="text-xs font-medium text-ink-secondary"
            >
              {tBusiness("profileBar.activeProfileLabel")}
            </label>
            <select
              id="comp-profile-switcher"
              value={activeProfile.id}
              onChange={(e) => setActiveBusinessProfile(e.target.value)}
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
          </div>
        )}

        <nav
          aria-label={tComp("pageTitle")}
          className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs"
        >
          <a
            href="#section-compliance-overview"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tComp("sectionJump.overview")}
          </a>
          <a
            href="#section-action-plan"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tComp("sectionJump.actionPlan")}
          </a>
          <a
            href="#section-requirements"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tComp("sectionJump.requirements")}
          </a>
          <a
            href="#section-drafts"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tComp("sectionJump.drafts")}
          </a>
          <a
            href="#section-evidence-index"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tComp("sectionJump.evidenceIndex")}
          </a>
          <a
            href="#section-audit-report"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tComp("sectionJump.auditReport")}
          </a>
          <a
            href="#section-readiness-pack"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tComp("sectionJump.readinessPack")}
          </a>
        </nav>
      </div>

      <ComplianceOverviewSection
        profile={activeProfile}
        requirements={profileRequirements}
        documents={profileDocs}
        conflicts={profileConflicts}
        auditChecks={auditChecks}
      />

      <UnifiedActionPlanSection tasks={profileTasks} />

      <RequirementTrackingSection
        requirements={profileRequirements}
        documents={profileDocs}
      />

      <MockApplicationDraftsSection
        drafts={profileDrafts}
        documents={profileDocs}
      />

      <EvidenceIndexSection
        profile={activeProfile}
        documents={profileDocs}
        requirements={profileRequirements}
      />

      <IndependentAuditSection checks={auditChecks} />

      <ReadinessPackSection
        profile={activeProfile}
        tasks={profileTasks}
        drafts={profileDrafts}
        documents={profileDocs}
        requirements={profileRequirements}
        auditChecks={auditChecks}
        scenarios={profileScenarios}
      />
    </div>
  );
}
