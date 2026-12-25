"use client";

import { useTranslations } from "next-intl";
import type {
  AuditCheckRecord,
  RequirementRecord,
} from "@/config/complianceReadiness";
import type {
  DocumentConflictRecord,
  EvidenceDocumentRecord,
} from "@/config/documents";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";

export type OverallReadinessStatus =
  | "blocked"
  | "requires_review"
  | "simulated_ready";

const READINESS_STATUS_STYLES: Record<OverallReadinessStatus, string> = {
  blocked: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  requires_review: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
  simulated_ready: "border-status-success-border bg-status-success-bg text-status-success-ink",
};

interface ComplianceOverviewSectionProps {
  profile: BusinessProfileRecord | null;
  requirements: readonly RequirementRecord[];
  documents: EvidenceDocumentRecord[];
  conflicts: DocumentConflictRecord[];
  auditChecks: AuditCheckRecord[];
}

export function computeOverallReadinessStatus(
  conflicts: DocumentConflictRecord[],
  auditChecks: AuditCheckRecord[]
): OverallReadinessStatus {
  const hasOpenConflicts = conflicts.some((c) => c.status !== "resolved");
  const hasCriticalFailure = auditChecks.some(
    (c) => c.critical && (c.result === "failed" || c.result === "blocked")
  );
  if (hasOpenConflicts || hasCriticalFailure) return "blocked";

  const hasPendingReviews = auditChecks.some(
    (c) => c.result === "requires_review" || c.result === "failed" || c.result === "blocked"
  );
  if (hasPendingReviews) return "requires_review";

  return "simulated_ready";
}

export function ComplianceOverviewSection({
  profile,
  requirements,
  documents,
  conflicts,
  auditChecks,
}: ComplianceOverviewSectionProps) {
  const tComp = useTranslations("compliance");

  const overallStatus = computeOverallReadinessStatus(conflicts, auditChecks);

  const applicableCount = requirements.filter(
    (r) => r.applicability === "applicable" || r.applicability === "conditional"
  ).length;
  const completedCount = requirements.filter((r) => r.completed).length;
  const pendingCount = requirements.filter(
    (r) => !r.completed && r.applicability !== "inapplicable"
  ).length;

  const incompleteGenesCount = profile
    ? Object.values(profile.genes).filter((g) => g.value === null).length
    : 0;
  const missingDocsCount = documents.filter(
    (d) =>
      d.verification_status === "incomplete" ||
      d.verification_status === "expired"
  ).length;
  const missingEvidenceCount = incompleteGenesCount + missingDocsCount;

  const unresolvedConflictsCount = conflicts.filter(
    (c) => c.status !== "resolved"
  ).length;
  const requiresHumanReviewCount = requirements.filter(
    (r) => r.requires_human_review
  ).length;

  const metrics = [
    {
      label: tComp("overview.metrics.applicableRequirements"),
      value: applicableCount,
    },
    {
      label: tComp("overview.metrics.completedRequirements"),
      value: completedCount,
    },
    {
      label: tComp("overview.metrics.pendingRequirements"),
      value: pendingCount,
    },
    {
      label: tComp("overview.metrics.missingEvidence"),
      value: missingEvidenceCount,
    },
    {
      label: tComp("overview.metrics.unresolvedConflicts"),
      value: unresolvedConflictsCount,
    },
    {
      label: tComp("overview.metrics.requiresHumanReview"),
      value: requiresHumanReviewCount,
    },
  ];

  return (
    <section
      id="section-compliance-overview"
      aria-labelledby="comp-overview-heading"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2
          id="comp-overview-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tComp("overview.heading")}
        </h2>
        <span
          className={`rounded border px-3 py-1 text-xs font-medium ${READINESS_STATUS_STYLES[overallStatus]}`}
        >
          {tComp("overview.overallStatusLabel")}:{" "}
          {tComp(`overview.statuses.${overallStatus}`)}
        </span>
      </div>

      {overallStatus === "blocked" && (
        <p className="rounded-md border border-status-danger-border bg-status-danger-bg px-4 py-3 text-xs font-medium text-status-danger-ink">
          {tComp("overview.criticalBlockerBanner")}
        </p>
      )}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {metrics.map((metric) => (
          <div
            key={metric.label}
            className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-4"
          >
            <p className="text-[11px] font-medium leading-snug text-ink-muted">
              {metric.label}
            </p>
            <p className="mt-2 text-2xl font-semibold text-ink">
              {metric.value}
            </p>
          </div>
        ))}
      </div>

      <p className="text-xs text-ink-secondary">
        {tComp("overview.distinctionNote")}
      </p>
    </section>
  );
}
