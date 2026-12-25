"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { AGENT_REGISTRY, type AgentRegistryKey } from "@/config/agents";
import {
  REQUIREMENT_APPLICABILITY_VALUES,
  type RequirementApplicability,
  type RequirementRecord,
} from "@/config/complianceReadiness";
import type { EvidenceDocumentRecord } from "@/config/documents";

const APPLICABILITY_STYLES: Record<RequirementApplicability, string> = {
  applicable: "border-status-success-border bg-status-success-bg text-status-success-ink",
  conditional: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
  inapplicable: "border-edge bg-canvas text-ink-secondary",
  unresolved: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
};

interface RequirementTrackingSectionProps {
  requirements: readonly RequirementRecord[];
  documents: EvidenceDocumentRecord[];
}

export function RequirementTrackingSection({
  requirements,
  documents,
}: RequirementTrackingSectionProps) {
  const tComp = useTranslations("compliance");
  const tAgents = useTranslations("agents");

  const [applicabilityFilter, setApplicabilityFilter] = useState<
    RequirementApplicability | "all"
  >("all");
  const [departmentFilter, setDepartmentFilter] = useState<
    AgentRegistryKey | "all"
  >("all");

  const filtered = useMemo(() => {
    return requirements.filter((req) => {
      if (
        applicabilityFilter !== "all" &&
        req.applicability !== applicabilityFilter
      ) {
        return false;
      }
      if (
        departmentFilter !== "all" &&
        req.department !== departmentFilter
      ) {
        return false;
      }
      return true;
    });
  }, [requirements, applicabilityFilter, departmentFilter]);

  return (
    <section
      id="section-requirements"
      aria-labelledby="requirements-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="requirements-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tComp("requirements.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">
          {tComp("requirements.subtitle")}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <select
          value={applicabilityFilter}
          onChange={(e) =>
            setApplicabilityFilter(
              e.target.value as RequirementApplicability | "all"
            )
          }
          aria-label={tComp("requirements.filterApplicability")}
          className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
        >
          <option value="all">
            {tComp("requirements.allApplicability")}
          </option>
          {REQUIREMENT_APPLICABILITY_VALUES.map((val) => (
            <option key={val} value={val}>
              {tComp(`requirements.applicabilityStates.${val}`)}
            </option>
          ))}
        </select>

        <select
          value={departmentFilter}
          onChange={(e) =>
            setDepartmentFilter(e.target.value as AgentRegistryKey | "all")
          }
          aria-label={tComp("requirements.filterDepartment")}
          className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
        >
          <option value="all">{tComp("requirements.allDepartments")}</option>
          {AGENT_REGISTRY.map((agent) => (
            <option key={agent.id} value={agent.translationKey}>
              {tAgents(`items.${agent.translationKey}.name`)}
            </option>
          ))}
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tComp("requirements.empty")}
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((req) => {
            const linkedDocs = documents.filter(
              (d) =>
                req.related_document_ids.includes(d.id) ||
                d.related_gene_ids.some((gid) =>
                  req.related_gene_ids.includes(gid)
                )
            );

            return (
              <article
                key={req.id}
                className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4"
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-ink-muted">
                        {req.id}
                      </span>
                      <span className="rounded border border-edge bg-canvas px-2 py-0.5 text-[11px] text-ink-secondary">
                        {tAgents(`items.${req.department}.name`)}
                      </span>
                    </div>
                    <h3 className="mt-1 text-sm font-semibold text-ink">
                      {tComp(`requirements.items.${req.translation_key}.title`)}
                    </h3>
                  </div>

                  <span
                    className={`w-fit shrink-0 rounded border px-2.5 py-0.5 text-[11px] font-medium ${APPLICABILITY_STYLES[req.applicability]}`}
                  >
                    {tComp(
                      `requirements.applicabilityStates.${req.applicability}`
                    )}
                  </span>
                </div>

                <div className="rounded border border-canvas-muted bg-canvas p-3 text-xs space-y-1">
                  <p className="font-medium text-ink-muted">
                    {tComp("requirements.labels.ruleReference")}
                  </p>
                  <p className="font-mono text-[11px] text-ink">
                    {req.original_clause}
                  </p>
                  <p className="text-ink-secondary">
                    {tComp(
                      `requirements.items.${req.translation_key}.explanation`
                    )}
                  </p>
                </div>

                <dl className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-3">
                  <div>
                    <dt className="font-medium text-ink-muted">
                      {tComp("requirements.labels.evidenceRequired")}
                    </dt>
                    <dd className="mt-1 text-ink-secondary">
                      {tComp(
                        `requirements.items.${req.translation_key}.evidenceRequired`
                      )}
                    </dd>
                  </div>

                  <div>
                    <dt className="font-medium text-ink-muted">
                      {tComp("requirements.labels.evidenceAvailable")}
                    </dt>
                    <dd className="mt-1 space-y-1">
                      {linkedDocs.length === 0 ? (
                        <span className="italic text-ink-muted">
                          {tComp("requirements.labels.noEvidenceAvailable")}
                        </span>
                      ) : (
                        linkedDocs.map((doc) => (
                          <div key={doc.id}>
                            <Link
                              href={`/documents?doc=${doc.id}`}
                              className="font-mono text-[11px] text-ink underline underline-offset-2"
                            >
                              {doc.name}
                            </Link>
                          </div>
                        ))
                      )}
                    </dd>
                  </div>

                  <div>
                    <dt className="font-medium text-ink-muted">
                      {tComp("requirements.labels.outstandingConditions")}
                    </dt>
                    <dd className="mt-1 text-ink-secondary">
                      {tComp(
                        `requirements.items.${req.translation_key}.outstanding`
                      )}
                    </dd>
                  </div>
                </dl>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
