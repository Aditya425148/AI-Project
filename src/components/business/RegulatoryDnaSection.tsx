"use client";

import { useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import {
  DNA_CATEGORIES,
  GENE_DEFINITIONS,
  type BusinessProfileRecord,
  type DnaCategory,
  type ExtractedGeneCandidate,
  type RegulatoryGene,
} from "@/config/regulatoryDna";
import {
  commitGeneChanges,
  dismissExtractedCandidate,
  type StagedGeneEdit,
} from "@/lib/businessStore";
import { GeneStatusBadge } from "./GeneStatusBadge";
import { GeneEditModal } from "./GeneEditModal";
import { ConfirmDnaChangesModal } from "./ConfirmDnaChangesModal";

function formatIsoDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toISOString().slice(0, 10);
}

interface RegulatoryDnaSectionProps {
  profile: BusinessProfileRecord;
}

export function RegulatoryDnaSection({ profile }: RegulatoryDnaSectionProps) {
  const tBusiness = useTranslations("myBusiness");

  const [activeCategory, setActiveCategory] = useState<DnaCategory>("identity");
  const [stagedEditsMap, setStagedEditsMap] = useState<
    Record<string, StagedGeneEdit>
  >({});
  const [editingGene, setEditingGene] = useState<RegulatoryGene | null>(null);
  const [editingInitialDraft, setEditingInitialDraft] =
    useState<StagedGeneEdit | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const stagedEditsList = useMemo(
    () => Object.values(stagedEditsMap),
    [stagedEditsMap]
  );

  const categoryGenes = useMemo(() => {
    return GENE_DEFINITIONS.filter((def) => def.category === activeCategory)
      .map((def) => profile.genes[def.gene_id])
      .filter((gene): gene is RegulatoryGene => Boolean(gene));
  }, [activeCategory, profile.genes]);

  function handleStageEdit(edit: StagedGeneEdit) {
    setStagedEditsMap((prev) => ({
      ...prev,
      [edit.gene_id]: edit,
    }));
  }

  function handleRevertStaged(geneId: string) {
    setStagedEditsMap((prev) => {
      const next = { ...prev };
      delete next[geneId];
      return next;
    });
  }

  function handleReviewExtracted(candidate: ExtractedGeneCandidate) {
    const existingGene = profile.genes[candidate.gene_id];
    if (!existingGene) return;

    setEditingGene(existingGene);
    setEditingInitialDraft({
      gene_id: candidate.gene_id,
      value: candidate.proposed_value,
      unit: candidate.proposed_unit,
      source_reference: candidate.source_reference,
      verification_status: candidate.proposed_status,
      extracted_candidate_id: candidate.id,
    });
  }

  function handleConfirmCommit(summaryNote: string) {
    commitGeneChanges(profile.id, stagedEditsList, summaryNote);
    setStagedEditsMap({});
    setConfirmOpen(false);
  }

  return (
    <section
      id="section-regulatory-dna"
      aria-labelledby="dna-heading"
      className="space-y-6"
    >
      <div>
        <h2
          id="dna-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tBusiness("dna.heading")}
        </h2>
        <p className="mt-1 text-sm text-ink-secondary">{tBusiness("dna.subtitle")}</p>
      </div>

      {profile.extracted_candidates.length > 0 && (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4">
          <div>
            <h3 className="text-sm font-semibold text-ink">
              {tBusiness("dna.extracted.heading")}
            </h3>
            <p className="mt-0.5 text-xs text-ink-secondary">
              {tBusiness("dna.extracted.subtitle")}
            </p>
          </div>

          <ul className="divide-y divide-canvas-muted">
            {profile.extracted_candidates.map((candidate) => {
              const currentGene = profile.genes[candidate.gene_id];
              if (!currentGene) return null;

              const isAlreadyStaged = Boolean(
                stagedEditsMap[candidate.gene_id]?.extracted_candidate_id ===
                  candidate.id
              );

              return (
                <li
                  key={candidate.id}
                  className="flex flex-col gap-3 py-3 first:pt-1 last:pb-1 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-ink">
                        {tBusiness(`dna.geneFields.${currentGene.field_key}`)}
                      </span>
                      <GeneStatusBadge status={candidate.proposed_status} />
                      {isAlreadyStaged && (
                        <span className="rounded border border-edge-active bg-btn-solid px-1.5 py-0.5 text-[11px] text-btn-solid-text">
                          {tBusiness("dna.geneLabels.stagedBadge")}
                        </span>
                      )}
                    </div>
                    <p className="text-ink">
                      <span className="text-ink-muted">
                        {tBusiness("dna.extracted.proposedValue")}:{" "}
                      </span>
                      <span className="font-medium">
                        {candidate.proposed_value}
                        {candidate.proposed_unit
                          ? ` ${candidate.proposed_unit}`
                          : ""}
                      </span>
                      <span className="mx-2 text-edge-strong">|</span>
                      <span className="text-ink-muted">
                        {tBusiness("dna.extracted.currentValue")}:{" "}
                      </span>
                      <span>
                        {currentGene.value
                          ? `${currentGene.value}${
                              currentGene.unit ? ` ${currentGene.unit}` : ""
                            }`
                          : tBusiness("overview.unknownValue")}
                      </span>
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      {tBusiness("dna.extracted.source")}:{" "}
                      {candidate.source_reference}
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleReviewExtracted(candidate)}
                      className="rounded border border-edge-strong bg-canvas px-2.5 py-1 text-xs font-medium text-ink hover:bg-canvas-muted"
                    >
                      {tBusiness("dna.extracted.stageReview")}
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        dismissExtractedCandidate(profile.id, candidate.id)
                      }
                      className="rounded border border-edge bg-card px-2.5 py-1 text-xs text-ink-secondary hover:text-ink"
                    >
                      {tBusiness("dna.extracted.dismiss")}
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {stagedEditsList.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-edge-active bg-card px-5 py-3.5">
          <span className="text-xs font-medium text-ink">
            {tBusiness("dna.stagingBar.pendingCount", {
              count: stagedEditsList.length,
            })}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setStagedEditsMap({})}
              className="rounded border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
            >
              {tBusiness("dna.stagingBar.discardAll")}
            </button>
            <button
              type="button"
              onClick={() => setConfirmOpen(true)}
              className="rounded bg-btn-solid px-3.5 py-1.5 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tBusiness("dna.stagingBar.reviewAndConfirm")}
            </button>
          </div>
        </div>
      )}

      <div
        role="tablist"
        aria-label={tBusiness("dna.heading")}
        className="flex flex-wrap gap-1.5 border-b border-edge pb-3"
      >
        {DNA_CATEGORIES.map((category) => {
          const isActive = category === activeCategory;
          const count = GENE_DEFINITIONS.filter(
            (g) => g.category === category
          ).length;

          return (
            <button
              key={category}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setActiveCategory(category)}
              className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                isActive
                  ? "border-accent bg-accent text-on-accent"
                  : "border-edge bg-card text-ink-secondary hover:border-edge-strong hover:text-ink"
              }`}
            >
              {tBusiness(`dna.categories.${category}`)} ({count})
            </button>
          );
        })}
      </div>

      <div role="tabpanel" className="space-y-3">
        {categoryGenes.map((gene) => {
          const staged = stagedEditsMap[gene.gene_id];
          const displayValue = staged ? staged.value : gene.value;
          const displayUnit = staged ? staged.unit : gene.unit;
          const displaySource = staged
            ? staged.source_reference
            : gene.source_reference;
          const displayStatus = staged
            ? staged.verification_status
            : gene.verification_status;

          const isUnknown =
            displayValue === null || displayValue.trim().length === 0;

          return (
            <article
              key={gene.gene_id}
              className={`rounded-lg border bg-card p-5 ${
                staged ? "border-edge-active" : "border-edge"
              }`}
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-ink">
                      {tBusiness(`dna.geneFields.${gene.field_key}`)}
                    </h3>
                    <GeneStatusBadge status={displayStatus} />
                    {staged && (
                      <span className="rounded border border-edge-active bg-btn-solid px-1.5 py-0.5 text-[11px] font-medium text-btn-solid-text">
                        {tBusiness("dna.geneLabels.stagedBadge")}
                      </span>
                    )}
                  </div>
                  <p className="font-mono text-[11px] text-ink-muted">
                    {tBusiness("dna.geneLabels.geneId")}: {gene.gene_id}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  {staged && (
                    <button
                      type="button"
                      onClick={() => handleRevertStaged(gene.gene_id)}
                      className="rounded border border-edge bg-card px-2.5 py-1 text-xs text-ink-secondary hover:text-ink"
                    >
                      {tBusiness("dna.geneLabels.revertStaged")}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setEditingGene(gene);
                      setEditingInitialDraft(staged ?? null);
                    }}
                    className="rounded border border-edge bg-canvas px-3 py-1 text-xs font-medium text-ink hover:border-edge-strong hover:bg-canvas-muted"
                  >
                    {isUnknown
                      ? tBusiness("dna.geneLabels.addMissing")
                      : tBusiness("dna.geneLabels.edit")}
                  </button>
                </div>
              </div>

              <dl className="mt-4 grid grid-cols-1 gap-4 border-t border-canvas-muted pt-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
                <div className="sm:col-span-2">
                  <dt className="font-medium text-ink-muted">
                    {tBusiness("dna.geneLabels.value")}
                  </dt>
                  <dd
                    className={`mt-1 text-sm ${
                      isUnknown
                        ? "italic text-ink-muted"
                        : "font-medium text-ink"
                    }`}
                  >
                    {isUnknown
                      ? tBusiness("dna.geneLabels.unknown")
                      : `${displayValue}${displayUnit ? ` (${displayUnit})` : ""}`}
                  </dd>
                </div>

                <div>
                  <dt className="font-medium text-ink-muted">
                    {tBusiness("dna.geneLabels.source")}
                  </dt>
                  <dd className="mt-1 text-xs text-ink-secondary">
                    {displaySource ?? tBusiness("dna.geneLabels.noneSource")}
                  </dd>
                </div>

                <div>
                  <dt className="font-medium text-ink-muted">
                    {tBusiness("dna.geneLabels.lastUpdated")} /{" "}
                    {tBusiness("dna.geneLabels.version")}
                  </dt>
                  <dd className="mt-1 font-mono text-xs text-ink-secondary">
                    {formatIsoDate(gene.last_updated)} · v{gene.version}
                  </dd>
                </div>
              </dl>
            </article>
          );
        })}
      </div>

      <GeneEditModal
        key={
          editingGene
            ? `${editingGene.gene_id}-${editingInitialDraft?.extracted_candidate_id ?? "edit"}`
            : "closed"
        }
        gene={editingGene}
        initialDraft={editingInitialDraft}
        onStage={handleStageEdit}
        onClose={() => {
          setEditingGene(null);
          setEditingInitialDraft(null);
        }}
      />

      <ConfirmDnaChangesModal
        open={confirmOpen}
        nextVersion={profile.current_version + 1}
        currentGenes={profile.genes}
        stagedEdits={stagedEditsList}
        onConfirm={handleConfirmCommit}
        onClose={() => setConfirmOpen(false)}
      />
    </section>
  );
}
