"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import {
  GENE_DEFINITIONS,
  type BusinessProfileRecord,
} from "@/config/regulatoryDna";
import { GeneStatusBadge } from "./GeneStatusBadge";

function formatSnapshotDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${date.toISOString().slice(0, 10)} ${date.toISOString().slice(11, 16)} UTC`;
}

interface VersionHistorySectionProps {
  profile: BusinessProfileRecord;
}

export function VersionHistorySection({ profile }: VersionHistorySectionProps) {
  const tBusiness = useTranslations("myBusiness");
  const [expandedVersion, setExpandedVersion] = useState<number | null>(
    profile.snapshots[0]?.version ?? null
  );

  return (
    <section
      id="section-version-history"
      aria-labelledby="versions-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="versions-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tBusiness("versions.heading")}
        </h2>
        <p className="mt-1 text-sm text-ink-secondary">
          {tBusiness("versions.subtitle")}
        </p>
      </div>

      <div className="space-y-3">
        {profile.snapshots.map((snapshot) => {
          const isCurrent = snapshot.version === profile.current_version;
          const isExpanded = expandedVersion === snapshot.version;
          const summaryText = snapshot.custom_summary
            ? snapshot.custom_summary
            : snapshot.summary_key
              ? tBusiness(`versions.summaries.${snapshot.summary_key}`)
              : tBusiness("versions.summaries.manualUpdateSummary");

          return (
            <article
              key={snapshot.version}
              className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5"
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-semibold text-ink">
                      {tBusiness("versions.versionLabel", {
                        version: snapshot.version,
                      })}
                    </span>
                    {isCurrent && (
                      <span className="rounded border border-status-success-border bg-status-success-bg px-2 py-0.5 text-[11px] font-medium text-status-success-ink">
                        {tBusiness("versions.currentTag")}
                      </span>
                    )}
                    <span className="text-xs text-ink-muted">
                      {tBusiness("versions.changedCount", {
                        count: snapshot.diff.length,
                      })}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-ink-secondary">{summaryText}</p>
                  <p className="mt-1 font-mono text-[11px] text-ink-muted">
                    {formatSnapshotDate(snapshot.created_at)}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() =>
                    setExpandedVersion(isExpanded ? null : snapshot.version)
                  }
                  className="w-fit shrink-0 rounded border border-edge bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-edge-strong hover:bg-canvas-muted"
                >
                  {isExpanded
                    ? tBusiness("versions.hideButton")
                    : tBusiness("versions.inspectButton")}
                </button>
              </div>

              {isExpanded && (
                <div className="mt-5 space-y-5 border-t border-edge pt-5">
                  <div>
                    <h3 className="mb-2.5 text-xs font-semibold text-ink">
                      {tBusiness("versions.diffHeading")}
                    </h3>
                    {snapshot.diff.length === 0 ? (
                      <p className="text-xs text-ink-muted">
                        {tBusiness("versions.noDiff")}
                      </p>
                    ) : (
                      <div className="overflow-x-auto rounded-md border border-edge">
                        <table className="w-full border-collapse text-left text-xs">
                          <thead>
                            <tr className="border-b border-edge bg-canvas text-ink-muted">
                              <th className="px-4 py-2 font-medium">
                                {tBusiness("dna.confirmModal.fieldColumn")}
                              </th>
                              <th className="px-4 py-2 font-medium">
                                {tBusiness("dna.confirmModal.previousColumn")}
                              </th>
                              <th className="px-4 py-2 font-medium">
                                {tBusiness("dna.confirmModal.newColumn")}
                              </th>
                              <th className="px-4 py-2 font-medium">
                                {tBusiness("dna.confirmModal.statusColumn")}
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-canvas-muted">
                            {snapshot.diff.map((change) => (
                              <tr key={change.gene_id}>
                                <td className="px-4 py-2.5 font-medium text-ink">
                                  {tBusiness(
                                    `dna.geneFields.${change.field_key}`
                                  )}
                                </td>
                                <td className="px-4 py-2.5 text-ink-secondary">
                                  {change.previous_value
                                    ? `${change.previous_value}${
                                        change.previous_unit
                                          ? ` ${change.previous_unit}`
                                          : ""
                                      }`
                                    : tBusiness("overview.unknownValue")}
                                </td>
                                <td className="px-4 py-2.5 font-medium text-ink">
                                  {change.new_value
                                    ? `${change.new_value}${
                                        change.new_unit
                                          ? ` ${change.new_unit}`
                                          : ""
                                      }`
                                    : tBusiness("overview.unknownValue")}
                                </td>
                                <td className="px-4 py-2.5">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <GeneStatusBadge
                                      status={change.previous_status}
                                    />
                                    <span className="text-ink-muted">→</span>
                                    <GeneStatusBadge
                                      status={change.new_status}
                                    />
                                  </div>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>

                  <div>
                    <h3 className="mb-2.5 text-xs font-semibold text-ink">
                      {tBusiness("versions.snapshotGenesHeading", {
                        version: snapshot.version,
                      })}
                    </h3>
                    <div className="overflow-x-auto rounded-md border border-edge">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-edge bg-canvas text-ink-muted">
                            <th className="px-4 py-2 font-medium">
                              {tBusiness("dna.confirmModal.fieldColumn")}
                            </th>
                            <th className="px-4 py-2 font-medium">
                              {tBusiness("dna.geneLabels.value")}
                            </th>
                            <th className="px-4 py-2 font-medium">
                              {tBusiness("dna.geneLabels.status")}
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-canvas-muted">
                          {GENE_DEFINITIONS.map((def) => {
                            const gene = snapshot.genes_snapshot[def.gene_id];
                            if (!gene) return null;
                            return (
                              <tr key={def.gene_id}>
                                <td className="px-4 py-2 text-ink-secondary">
                                  {tBusiness(`dna.geneFields.${gene.field_key}`)}
                                </td>
                                <td className="px-4 py-2 text-ink">
                                  {gene.value
                                    ? `${gene.value}${
                                        gene.unit ? ` ${gene.unit}` : ""
                                      }`
                                    : tBusiness("overview.unknownValue")}
                                </td>
                                <td className="px-4 py-2">
                                  <GeneStatusBadge
                                    status={gene.verification_status}
                                  />
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
