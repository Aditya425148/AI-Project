"use client";

import { useMemo } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  INITIAL_ACTIVITY_LOGS,
  INITIAL_AGENT_EXECUTIONS,
  type ActivityLogRecord,
} from "@/config/activityLogs";
import { INITIAL_DOCUMENTS } from "@/config/documents";
import {
  setActiveBusinessProfile,
  useBusinessStore,
} from "@/lib/businessStore";
import { useAllDigitalTwinScenarios } from "@/lib/digitalTwinStore";
import { useDocumentsStore } from "@/lib/documentsStore";
import { ActivityOverviewSection } from "./ActivityOverviewSection";
import { AgentExecutionMonitorSection } from "./AgentExecutionMonitorSection";
import { AuditTrailSection } from "./AuditTrailSection";

const SEEDED_DOC_IDS = new Set(INITIAL_DOCUMENTS.map((d) => d.id));
const SEEDED_SCENARIO_IDS = new Set([
  "scen-commercial-expansion",
  "scen-second-facility",
]);

export function ActivityView() {
  const tActivity = useTranslations("activity");
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const { profiles, activeProfileId } = useBusinessStore();
  const { documents } = useDocumentsStore();
  const allScenarios = useAllDigitalTwinScenarios();

  const activeProfile =
    profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null;

  const activeProfileIdResolved =
    activeProfile?.id ?? "biz-sahyadri-naturals";
  const isSeededProfile = activeProfileIdResolved === "biz-sahyadri-naturals";

  const activeBusinessName =
    activeProfile?.genes["dna.identity.business_name"]?.value ??
    tBusiness("overview.unknownValue");

  const profileDocs = useMemo(
    () => documents.filter((d) => d.profile_id === activeProfileIdResolved),
    [documents, activeProfileIdResolved]
  );

  const profileScenarios = useMemo(
    () => allScenarios.filter((s) => s.profile_id === activeProfileIdResolved),
    [allScenarios, activeProfileIdResolved]
  );

  const combinedActivities = useMemo(() => {
    const baseLogs: ActivityLogRecord[] = isSeededProfile
      ? [...INITIAL_ACTIVITY_LOGS]
      : [];

    if (activeProfile) {
      for (const snap of activeProfile.snapshots) {
        if (isSeededProfile && snap.version <= 2) continue;
        baseLogs.push({
          id: `ACT-DNA-V${snap.version}`,
          event_type:
            snap.version === 1
              ? "business_profile_updated"
              : "regulatory_dna_version_created",
          category: "business_dna",
          department: null,
          timestamp: snap.created_at,
          actor_type: "user",
          actor_key: "userOpsLead",
          business_id: activeProfile.id,
          business_name: activeBusinessName,
          related_reference: `Regulatory DNA v${snap.version}`,
          related_href: "/my-business#section-version-history",
          status: "completed",
          trace_id: `TRC-DNA-V${snap.version}`,
        });
      }
    }

    for (const doc of profileDocs) {
      if (isSeededProfile && SEEDED_DOC_IDS.has(doc.id)) continue;
      baseLogs.push({
        id: `ACT-${doc.id.toUpperCase()}`,
        event_type: "document_uploaded",
        category: "documents_evidence",
        department: null,
        timestamp: doc.uploaded_at,
        actor_type: "user",
        actor_key: "userOpsLead",
        business_id: doc.profile_id,
        business_name: activeBusinessName,
        related_reference: doc.name,
        related_href: `/documents?doc=${doc.id}`,
        status: "completed",
        trace_id: `TRC-${doc.id.slice(-4).toUpperCase()}`,
      });
    }

    for (const scen of profileScenarios) {
      if (isSeededProfile && SEEDED_SCENARIO_IDS.has(scen.id)) continue;
      baseLogs.push({
        id: `ACT-${scen.id.toUpperCase()}`,
        event_type: scen.evaluation
          ? "regulatory_evaluation_performed"
          : "digital_twin_scenario_created",
        category: "digital_twin",
        department: null,
        timestamp: scen.updated_at,
        actor_type: "user",
        actor_key: "userOpsLead",
        business_id: scen.profile_id,
        business_name: activeBusinessName,
        related_reference: scen.custom_title ?? scen.id,
        related_href: "/digital-twin",
        status: "completed",
        trace_id: `TRC-${scen.id.slice(-4).toUpperCase()}`,
      });
    }

    return baseLogs.sort((a, b) => b.timestamp.localeCompare(a.timestamp));
  }, [
    isSeededProfile,
    activeProfile,
    activeBusinessName,
    profileDocs,
    profileScenarios,
  ]);

  const profileExecutions = useMemo(
    () => (isSeededProfile ? INITIAL_AGENT_EXECUTIONS : []),
    [isSeededProfile]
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
            {tActivity("pageTitle")}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            {tActivity("pageSubtitle")}
          </p>
        </div>

        <p className="rounded-md border border-edge bg-canvas-muted px-4 py-2.5 text-xs text-ink-secondary">
          {tActivity("mockNotice")}
        </p>

        {profiles.length > 1 && activeProfile && (
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-edge bg-card px-4 py-2.5">
            <label
              htmlFor="activity-profile-switcher"
              className="text-xs font-medium text-ink-secondary"
            >
              {tBusiness("profileBar.activeProfileLabel")}
            </label>
            <select
              id="activity-profile-switcher"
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
          aria-label={tActivity("pageTitle")}
          className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs"
        >
          <a
            href="#section-timeline"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tActivity("sectionJump.timeline")}
          </a>
          <a
            href="#section-execution-monitor"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tActivity("sectionJump.executionMonitor")}
          </a>
          <a
            href="#section-audit-trail"
            className="font-medium text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
          >
            {tActivity("sectionJump.auditTrail")}
          </a>
        </nav>
      </div>

      <ActivityOverviewSection activities={combinedActivities} />

      <AgentExecutionMonitorSection executions={profileExecutions} />

      <AuditTrailSection profile={activeProfile} scenarios={profileScenarios} />
    </div>
  );
}
