"use client";

import { useTranslations } from "next-intl";
import type {
  AuditCheckRecord,
  AuditCheckResult,
} from "@/config/complianceReadiness";

const AUDIT_RESULT_STYLES: Record<AuditCheckResult, string> = {
  passed: "border-status-success-border bg-status-success-bg text-status-success-ink",
  failed: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  blocked: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  requires_review: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
};

interface IndependentAuditSectionProps {
  checks: AuditCheckRecord[];
}

export function IndependentAuditSection({
  checks,
}: IndependentAuditSectionProps) {
  const tComp = useTranslations("compliance");

  const hasCriticalBlockers = checks.some(
    (c) => c.critical && (c.result === "failed" || c.result === "blocked")
  );

  return (
    <section
      id="section-audit-report"
      aria-labelledby="audit-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="audit-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tComp("audit.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">{tComp("audit.subtitle")}</p>
      </div>

      <p className="rounded-md border border-edge bg-canvas-muted px-4 py-2.5 text-xs text-ink-secondary">
        {tComp("audit.disclaimer")}
      </p>

      {hasCriticalBlockers ? (
        <p className="rounded-md border border-status-danger-border bg-status-danger-bg px-4 py-2.5 text-xs font-medium text-status-danger-ink">
          {tComp("audit.blockedAlert")}
        </p>
      ) : (
        <p className="rounded-md border border-status-success-border bg-status-success-bg px-4 py-2.5 text-xs text-status-success-ink">
          {tComp("audit.passedAlert")}
        </p>
      )}

      <div className="overflow-x-auto rounded-lg border border-edge bg-card">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-edge bg-canvas text-ink-muted">
              <th className="px-4 py-3 font-medium">
                {tComp("audit.columns.checkId")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tComp("audit.columns.description")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tComp("audit.columns.result")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tComp("audit.columns.relatedEvidence")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tComp("audit.columns.relatedRequirement")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tComp("audit.columns.explanation")}
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-canvas-muted">
            {checks.map((check) => (
              <tr key={check.id}>
                <td className="px-4 py-3 font-mono font-medium text-ink">
                  {check.id}
                </td>
                <td className="px-4 py-3 font-medium text-ink">
                  {tComp(`audit.checks.${check.check_type}.description`)}
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${AUDIT_RESULT_STYLES[check.result]}`}
                  >
                    {tComp(`audit.results.${check.result}`)}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                  {check.related_evidence}
                </td>
                <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                  {check.related_requirement_id}
                </td>
                <td className="px-4 py-3 text-ink-secondary">
                  {check.result === "passed"
                    ? tComp(
                        `audit.checks.${check.check_type}.explanationPassed`
                      )
                    : tComp(
                        `audit.checks.${check.check_type}.explanationIssue`
                      )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
