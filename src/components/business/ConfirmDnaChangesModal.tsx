"use client";

import { useEffect, useId, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import type { RegulatoryGene } from "@/config/regulatoryDna";
import type { StagedGeneEdit } from "@/lib/businessStore";
import { GeneStatusBadge } from "./GeneStatusBadge";

interface ConfirmDnaChangesModalProps {
  open: boolean;
  nextVersion: number;
  currentGenes: Record<string, RegulatoryGene>;
  stagedEdits: StagedGeneEdit[];
  onConfirm: (summaryNote: string) => void;
  onClose: () => void;
}

export function ConfirmDnaChangesModal({
  open,
  nextVersion,
  currentGenes,
  stagedEdits,
  onConfirm,
  onClose,
}: ConfirmDnaChangesModalProps) {
  const tBusiness = useTranslations("myBusiness");
  const [summaryNote, setSummaryNote] = useState("");
  const summaryInputId = useId();

  useEffect(() => {
    if (!open) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onConfirm(summaryNote);
    setSummaryNote("");
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dna-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-backdrop p-4"
      onClick={onClose}
    >
      <div
        className="flex max-h-[85vh] w-full max-w-3xl flex-col rounded-lg border border-edge bg-card"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="border-b border-edge px-6 py-4">
          <h2
            id="confirm-dna-title"
            className="text-base font-semibold text-ink"
          >
            {tBusiness("dna.confirmModal.title")}
          </h2>
          <p className="mt-1 text-xs text-ink-secondary">
            {tBusiness("dna.confirmModal.subtitle", { nextVersion })}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-1 flex-col overflow-hidden">
          <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
            <div className="overflow-x-auto rounded-md border border-edge">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-edge bg-canvas text-ink-muted">
                    <th className="px-4 py-2.5 font-medium">
                      {tBusiness("dna.confirmModal.fieldColumn")}
                    </th>
                    <th className="px-4 py-2.5 font-medium">
                      {tBusiness("dna.confirmModal.previousColumn")}
                    </th>
                    <th className="px-4 py-2.5 font-medium">
                      {tBusiness("dna.confirmModal.newColumn")}
                    </th>
                    <th className="px-4 py-2.5 font-medium">
                      {tBusiness("dna.confirmModal.statusColumn")}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-canvas-muted">
                  {stagedEdits.map((edit) => {
                    const existing = currentGenes[edit.gene_id];
                    if (!existing) return null;

                    return (
                      <tr key={edit.gene_id}>
                        <td className="px-4 py-3 font-medium text-ink">
                          <div>
                            {tBusiness(`dna.geneFields.${existing.field_key}`)}
                          </div>
                          <div className="mt-0.5 font-mono text-[11px] text-ink-muted">
                            {existing.gene_id}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-ink-secondary">
                          {existing.value
                            ? `${existing.value}${existing.unit ? ` ${existing.unit}` : ""}`
                            : tBusiness("overview.unknownValue")}
                        </td>
                        <td className="px-4 py-3 font-medium text-ink">
                          {edit.value
                            ? `${edit.value}${edit.unit ? ` ${edit.unit}` : ""}`
                            : tBusiness("overview.unknownValue")}
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <GeneStatusBadge
                              status={existing.verification_status}
                            />
                            <span className="text-ink-muted">→</span>
                            <GeneStatusBadge
                              status={
                                edit.value ? edit.verification_status : "incomplete"
                              }
                            />
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div>
              <label
                htmlFor={summaryInputId}
                className="block text-xs font-medium text-ink-secondary"
              >
                {tBusiness("dna.confirmModal.summaryLabel")}
              </label>
              <input
                id={summaryInputId}
                type="text"
                value={summaryNote}
                onChange={(event) => setSummaryNote(event.target.value)}
                placeholder={tBusiness("dna.confirmModal.summaryPlaceholder")}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-edge bg-canvas px-6 py-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-edge bg-card px-3.5 py-2 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
            >
              {tBusiness("dna.confirmModal.cancelButton")}
            </button>
            <button
              type="submit"
              className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tBusiness("dna.confirmModal.confirmButton")}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
