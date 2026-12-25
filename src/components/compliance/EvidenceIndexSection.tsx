"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import type { RequirementRecord } from "@/config/complianceReadiness";
import type { EvidenceDocumentRecord } from "@/config/documents";
import {
  GENE_DEFINITIONS,
  type BusinessProfileRecord,
} from "@/config/regulatoryDna";
import { DocumentStatusBadge } from "@/components/documents/DocumentStatusBadge";

interface EvidenceIndexSectionProps {
  profile: BusinessProfileRecord | null;
  documents: EvidenceDocumentRecord[];
  requirements: readonly RequirementRecord[];
}

export function EvidenceIndexSection({
  profile,
  documents,
  requirements,
}: EvidenceIndexSectionProps) {
  const tComp = useTranslations("compliance");
  const tBusiness = useTranslations("myBusiness");
  const [search, setSearch] = useState("");

  const indexRows = useMemo(() => {
    const rows: Array<{
      id: string;
      factLabel: string;
      factValue: string;
      document: EvidenceDocumentRecord;
      pageReference: string;
      requirementIds: string[];
    }> = [];

    for (const doc of documents) {
      const geneIds =
        doc.related_gene_ids.length > 0 ? doc.related_gene_ids : [null];

      for (const gid of geneIds) {
        const geneDef = gid
          ? GENE_DEFINITIONS.find((g) => g.gene_id === gid) ?? null
          : null;
        const factLabel = geneDef
          ? tBusiness(`dna.geneFields.${geneDef.field_key}`)
          : doc.name;
        const geneValue =
          gid && profile?.genes[gid]?.value
            ? `${profile.genes[gid].value}${
                profile.genes[gid].unit ? ` ${profile.genes[gid].unit}` : ""
              }`
            : tComp("drafts.unknownValue");

        const extractMatch = gid
          ? doc.extracted_fields.find((f) => f.target_gene_id === gid)
          : doc.extracted_fields[0];

        const linkedReqIds = requirements
          .filter(
            (r) =>
              r.related_document_ids.includes(doc.id) ||
              (gid !== null && r.related_gene_ids.includes(gid))
          )
          .map((r) => r.id);

        rows.push({
          id: `${doc.id}-${gid ?? "general"}`,
          factLabel,
          factValue: geneValue,
          document: doc,
          pageReference:
            extractMatch?.page_reference ?? tComp("evidenceIndex.noPageRef"),
          requirementIds: linkedReqIds,
        });
      }
    }

    return rows;
  }, [documents, profile, requirements, tBusiness, tComp]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return indexRows;
    return indexRows.filter(
      (row) =>
        row.factLabel.toLowerCase().includes(q) ||
        row.document.name.toLowerCase().includes(q) ||
        row.requirementIds.some((id) => id.toLowerCase().includes(q))
    );
  }, [indexRows, search]);

  return (
    <section
      id="section-evidence-index"
      aria-labelledby="evidence-index-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="evidence-index-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tComp("evidenceIndex.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">
          {tComp("evidenceIndex.subtitle")}
        </p>
      </div>

      <input
        type="text"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder={tComp("evidenceIndex.searchPlaceholder")}
        aria-label={tComp("evidenceIndex.searchPlaceholder")}
        className="w-full rounded-md border border-edge bg-card px-3.5 py-2 text-xs text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
      />

      {filtered.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tComp("evidenceIndex.empty")}
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-edge bg-card">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-edge bg-canvas text-ink-muted">
                <th className="px-4 py-3 font-medium">
                  {tComp("evidenceIndex.columns.businessFact")}
                </th>
                <th className="px-4 py-3 font-medium">
                  {tComp("evidenceIndex.columns.document")}
                </th>
                <th className="px-4 py-3 font-medium">
                  {tComp("evidenceIndex.columns.pageRef")}
                </th>
                <th className="px-4 py-3 font-medium">
                  {tComp("evidenceIndex.columns.requirement")}
                </th>
                <th className="px-4 py-3 font-medium">
                  {tComp("evidenceIndex.columns.status")}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-canvas-muted">
              {filtered.map((row) => (
                <tr key={row.id}>
                  <td className="px-4 py-3">
                    <div className="font-medium text-ink">
                      {row.factLabel}
                    </div>
                    <div className="mt-0.5 text-[11px] text-ink-muted">
                      {row.factValue}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <Link
                      href={`/documents?doc=${row.document.id}`}
                      className="font-mono text-[11px] text-ink underline underline-offset-2"
                    >
                      {row.document.name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-ink-secondary">
                    {row.pageReference}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                    {row.requirementIds.length > 0
                      ? row.requirementIds.join(", ")
                      : tComp("evidenceIndex.noRequirement")}
                  </td>
                  <td className="px-4 py-3">
                    <DocumentStatusBadge
                      status={row.document.verification_status}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
