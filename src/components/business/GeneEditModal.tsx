"use client";

import { useEffect, useId, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import {
  GENE_STATUS_VALUES,
  type GeneVerificationStatus,
  type RegulatoryGene,
} from "@/config/regulatoryDna";
import type { StagedGeneEdit } from "@/lib/businessStore";

interface GeneEditModalProps {
  gene: RegulatoryGene | null;
  initialDraft: StagedGeneEdit | null;
  onStage: (edit: StagedGeneEdit) => void;
  onClose: () => void;
}

export function GeneEditModal({
  gene,
  initialDraft,
  onStage,
  onClose,
}: GeneEditModalProps) {
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const [value, setValue] = useState(
    initialDraft?.value ?? gene?.value ?? ""
  );
  const [unit, setUnit] = useState(initialDraft?.unit ?? gene?.unit ?? "");
  const [sourceReference, setSourceReference] = useState(
    initialDraft?.source_reference ?? gene?.source_reference ?? ""
  );
  const [status, setStatus] = useState<GeneVerificationStatus>(
    initialDraft?.verification_status ??
      (gene?.verification_status === "incomplete"
        ? "user_reported"
        : gene?.verification_status ?? "user_reported")
  );

  const valueId = useId();
  const unitId = useId();
  const sourceId = useId();
  const statusId = useId();

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  if (!gene) return null;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!gene) return;

    const trimmedValue = value.trim();
    const resolvedStatus: GeneVerificationStatus =
      trimmedValue.length === 0 ? "incomplete" : status;

    onStage({
      gene_id: gene.gene_id,
      value: trimmedValue.length > 0 ? trimmedValue : null,
      unit: unit.trim().length > 0 ? unit.trim() : null,
      source_reference:
        trimmedValue.length > 0 && sourceReference.trim().length > 0
          ? sourceReference.trim()
          : trimmedValue.length > 0
            ? "User Update"
            : null,
      verification_status: resolvedStatus,
      extracted_candidate_id: initialDraft?.extracted_candidate_id,
    });
    onClose();
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="gene-editor-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-backdrop p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-edge pb-4">
          <div>
            <h2
              id="gene-editor-title"
              className="text-base font-semibold text-ink"
            >
              {tBusiness("dna.editor.title")}
            </h2>
            <p className="mt-1 text-xs text-ink-secondary">
              {tBusiness(`dna.geneFields.${gene.field_key}`)} —{" "}
              <span className="font-mono text-[11px]">{gene.gene_id}</span>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded border border-edge px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
          >
            {tCommon("actions.close")}
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label
              htmlFor={valueId}
              className="block text-xs font-medium text-ink-secondary"
            >
              {tBusiness("dna.editor.valueLabel")}
            </label>
            <textarea
              id={valueId}
              rows={2}
              value={value}
              onChange={(event) => setValue(event.target.value)}
              placeholder={tBusiness("dna.editor.valuePlaceholder")}
              className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor={unitId}
                className="block text-xs font-medium text-ink-secondary"
              >
                {tBusiness("dna.editor.unitLabel")}
              </label>
              <input
                id={unitId}
                type="text"
                value={unit}
                onChange={(event) => setUnit(event.target.value)}
                placeholder={tBusiness("dna.editor.unitPlaceholder")}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div>
              <label
                htmlFor={statusId}
                className="block text-xs font-medium text-ink-secondary"
              >
                {tBusiness("dna.editor.statusLabel")}
              </label>
              <select
                id={statusId}
                value={value.trim().length === 0 ? "incomplete" : status}
                disabled={value.trim().length === 0}
                onChange={(event) =>
                  setStatus(event.target.value as GeneVerificationStatus)
                }
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65 disabled:bg-canvas disabled:text-ink-muted"
              >
                {GENE_STATUS_VALUES.map((st) => (
                  <option key={st} value={st}>
                    {tBusiness(`dna.geneStatuses.${st}`)}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor={sourceId}
              className="block text-xs font-medium text-ink-secondary"
            >
              {tBusiness("dna.editor.sourceLabel")}
            </label>
            <input
              id={sourceId}
              type="text"
              value={sourceReference}
              onChange={(event) => setSourceReference(event.target.value)}
              placeholder={tBusiness("dna.editor.sourcePlaceholder")}
              className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-edge pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-edge bg-card px-3.5 py-2 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
            >
              {tCommon("actions.cancel")}
            </button>
            <button
              type="submit"
              className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tBusiness("dna.editor.stageChange")}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
