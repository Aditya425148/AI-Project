"use client";

import { useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import type { DigitalTwinScenario } from "@/config/digitalTwin";
import {
  GENE_DEFINITIONS,
  type BusinessProfileRecord,
} from "@/config/regulatoryDna";
import { getScenarioDisplay } from "@/lib/digitalTwinDisplay";
import { formatUtcTimestamp } from "./ActivityDetailModal";

type AuditRecordKind = "confirmed_dna" | "hypothetical_twin";
type AuditConfirmStatus =
  | "confirmed"
  | "pending_confirmation"
  | "hypothetical_only";

interface AuditTrailEntry {
  id: string;
  record_kind: AuditRecordKind;
  field_label: string;
  previous_value: string | null;
  updated_value: string | null;
  changed_by_key: "userProfile" | "systemReview" | "twinSandbox";
  occurred_at: string;
  previous_dna_version: number;
  new_dna_version: number | null;
  associated_evidence: string;
  confirmation_status: AuditConfirmStatus;
}

interface AuditTrailSectionProps {
  profile: BusinessProfileRecord | null;
  scenarios: DigitalTwinScenario[];
}

export function AuditTrailSection({
  profile,
  scenarios,
}: AuditTrailSectionProps) {
  const tActivity = useTranslations("activity");
  const tBusiness = useTranslations("myBusiness");
  const tTwin = useTranslations("digitalTwin");

  const [scopeFilter, setScopeFilter] = useState<"all" | AuditRecordKind>("all");

  const entries = useMemo(() => {
    const list: AuditTrailEntry[] = [];

    if (profile) {
      for (const snap of profile.snapshots) {
        const prevVersion = Math.max(0, snap.version - 1);
        for (const diff of snap.diff) {
          const geneSnapshot = snap.genes_snapshot[diff.gene_id];
          list.push({
            id: `snap-v${snap.version}-${diff.gene_id}`,
            record_kind: "confirmed_dna",
            field_label: tBusiness(`dna.geneFields.${diff.field_key}`),
            previous_value: diff.previous_value
              ? `${diff.previous_value}${diff.previous_unit ? ` ${diff.previous_unit}` : ""}`
              : null,
            updated_value: diff.new_value
              ? `${diff.new_value}${diff.new_unit ? ` ${diff.new_unit}` : ""}`
              : null,
            changed_by_key: "userProfile",
            occurred_at: snap.created_at,
            previous_dna_version: prevVersion,
            new_dna_version: snap.version,
            associated_evidence:
              geneSnapshot?.source_reference ??
              tBusiness("dna.geneLabels.noneSource"),
            confirmation_status: "confirmed",
          });
        }
      }

      for (const cand of profile.extracted_candidates) {
        const def = GENE_DEFINITIONS.find((g) => g.gene_id === cand.gene_id);
        const currentGene = profile.genes[cand.gene_id];
        list.push({
          id: `pending-${cand.id}`,
          record_kind: "confirmed_dna",
          field_label: def
            ? tBusiness(`dna.geneFields.${def.field_key}`)
            : cand.gene_id,
          previous_value: currentGene?.value
            ? `${currentGene.value}${currentGene.unit ? ` ${currentGene.unit}` : ""}`
            : null,
          updated_value: `${cand.proposed_value}${cand.proposed_unit ? ` ${cand.proposed_unit}` : ""}`,
          changed_by_key: "systemReview",
          occurred_at: cand.extracted_at,
          previous_dna_version: profile.current_version,
          new_dna_version: null,
          associated_evidence: cand.source_reference,
          confirmation_status: "pending_confirmation",
        });
      }
    }

    for (const scen of scenarios) {
      const { title } = getScenarioDisplay(scen, tTwin);
      const changedFacts = scen.evaluation?.changed_facts ?? [];
      for (const fact of changedFacts) {
        list.push({
          id: `twin-${scen.id}-${fact.gene_id}`,
          record_kind: "hypothetical_twin",
          field_label: tBusiness(`dna.geneFields.${fact.field_key}`),
          previous_value: fact.baseline_value
            ? `${fact.baseline_value}${fact.unit ? ` ${fact.unit}` : ""}`
            : null,
          updated_value: fact.proposed_value
            ? `${fact.proposed_value}${fact.unit ? ` ${fact.unit}` : ""}`
            : null,
          changed_by_key: "twinSandbox",
          occurred_at: scen.updated_at,
          previous_dna_version: scen.baseline_version,
          new_dna_version: null,
          associated_evidence: title,
          confirmation_status: "hypothetical_only",
        });
      }
    }

    return list.sort((a, b) => b.occurred_at.localeCompare(a.occurred_at));
  }, [profile, scenarios, tBusiness, tTwin]);

  const filtered = useMemo(() => {
    if (scopeFilter === "all") return entries;
    return entries.filter((e) => e.record_kind === scopeFilter);
  }, [entries, scopeFilter]);

  return (
    <section
      id="section-audit-trail"
      aria-labelledby="audit-trail-heading"
      className="space-y-4"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2
            id="audit-trail-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            {tActivity("auditTrail.heading")}
          </h2>
          <p className="mt-1 text-xs text-ink-secondary">
            {tActivity("auditTrail.subtitle")}
          </p>
        </div>

        <select
          value={scopeFilter}
          onChange={(e) =>
            setScopeFilter(e.target.value as "all" | AuditRecordKind)
          }
          aria-label={tActivity("auditTrail.filterLabel")}
          className="rounded-md border border-edge bg-card px-3 py-1.5 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
        >
          <option value="all">{tActivity("auditTrail.filters.all")}</option>
          <option value="confirmed_dna">
            {tActivity("auditTrail.filters.confirmed_dna")}
          </option>
          <option value="hypothetical_twin">
            {tActivity("auditTrail.filters.hypothetical_twin")}
          </option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-lg border border-edge bg-card">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-edge bg-canvas text-ink-muted">
              <th className="px-4 py-3 font-medium">
                {tActivity("auditTrail.columns.recordKind")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("auditTrail.columns.change")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("auditTrail.columns.actorTime")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("auditTrail.columns.version")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("auditTrail.columns.evidence")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("auditTrail.columns.confirmation")}
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-canvas-muted">
            {filtered.length === 0 ? (
              <tr>
                <td
                  colSpan={6}
                  className="px-4 py-8 text-center text-xs text-ink-muted"
                >
                  {tActivity("filters.empty")}
                </td>
              </tr>
            ) : (
              filtered.map((entry) => (
                <tr key={entry.id}>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${
                        entry.record_kind === "confirmed_dna"
                          ? "border-status-success-border bg-status-success-bg text-status-success-ink"
                          : "border-status-warning-border bg-status-warning-bg text-status-warning-ink"
                      }`}
                    >
                      {tActivity(`auditTrail.kinds.${entry.record_kind}`)}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-ink">
                      {entry.field_label}
                    </div>
                    <div className="mt-0.5 text-ink-secondary">
                      <span>
                        {entry.previous_value ??
                          tActivity("auditTrail.unknownValue")}
                      </span>
                      <span className="mx-1.5 text-ink-muted">→</span>
                      <span className="font-medium text-ink">
                        {entry.updated_value ??
                          tActivity("auditTrail.unknownValue")}
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-ink-secondary">
                    <div>
                      {tActivity(`auditTrail.actors.${entry.changed_by_key}`)}
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] text-ink-muted">
                      {formatUtcTimestamp(entry.occurred_at)}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink">
                    {entry.new_dna_version !== null
                      ? `v${entry.previous_dna_version} → v${entry.new_dna_version}`
                      : tActivity("auditTrail.noBaselineChange", {
                          version: entry.previous_dna_version,
                        })}
                  </td>
                  <td className="px-4 py-3 text-ink-secondary">
                    {entry.associated_evidence}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${
                        entry.confirmation_status === "confirmed"
                          ? "border-status-success-border bg-status-success-bg text-status-success-ink"
                          : entry.confirmation_status === "pending_confirmation"
                            ? "border-status-danger-border bg-status-danger-bg text-status-danger-ink"
                            : "border-status-warning-border bg-status-warning-bg text-status-warning-ink"
                      }`}
                    >
                      {tActivity(
                        `auditTrail.confirmStatuses.${entry.confirmation_status}`
                      )}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
