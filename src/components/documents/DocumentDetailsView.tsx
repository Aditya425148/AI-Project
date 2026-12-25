"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { GENE_DEFINITIONS } from "@/config/regulatoryDna";
import type { EvidenceDocumentRecord } from "@/config/documents";
import {
  confirmExtractedFieldToDna,
  renameEvidenceDocument,
  updateDocumentGeneAssociations,
} from "@/lib/documentsStore";
import { DocumentStatusBadge } from "./DocumentStatusBadge";
import { formatDocumentSize } from "./DocumentUploadZone";

function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${date.toISOString().slice(0, 10)} ${date.toISOString().slice(11, 16)} UTC`;
}

interface DocumentDetailsViewProps {
  document: EvidenceDocumentRecord;
  profileId: string;
  businessName: string;
}

export function DocumentDetailsView({
  document,
  profileId,
  businessName,
}: DocumentDetailsViewProps) {
  const tDocs = useTranslations("documents");
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const [renaming, setRenaming] = useState(false);
  const [nameDraft, setNameDraft] = useState(document.name);

  const [selectedGeneIds, setSelectedGeneIds] = useState<string[]>(
    document.related_gene_ids
  );
  const [genesSavedNotice, setGenesSavedNotice] = useState(false);

  const [editedExtracts, setEditedExtracts] = useState<Record<string, string>>(
    () => {
      const map: Record<string, string> = {};
      for (const f of document.extracted_fields) {
        map[f.id] = f.extracted_value;
      }
      return map;
    }
  );

  function toggleGeneId(geneId: string) {
    setGenesSavedNotice(false);
    setSelectedGeneIds((prev) =>
      prev.includes(geneId)
        ? prev.filter((id) => id !== geneId)
        : [...prev, geneId]
    );
  }

  function handleSaveGenes() {
    updateDocumentGeneAssociations(document.id, selectedGeneIds);
    setGenesSavedNotice(true);
  }

  function handleSaveRename(event: FormEvent) {
    event.preventDefault();
    if (!nameDraft.trim()) return;
    renameEvidenceDocument(document.id, nameDraft);
    setRenaming(false);
  }

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <div className="border-b border-edge pb-4">
        <Link
          href="/documents"
          className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
        >
          {tDocs("details.backToDocuments")}
        </Link>

        <div className="mt-2.5 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex-1 min-w-0">
            {renaming ? (
              <form
                onSubmit={handleSaveRename}
                className="flex flex-wrap items-center gap-2"
              >
                <input
                  type="text"
                  value={nameDraft}
                  onChange={(e) => setNameDraft(e.target.value)}
                  autoFocus
                  className="w-full sm:w-auto sm:min-w-[240px] flex-1 rounded-md border border-edge-active bg-card px-3 py-1.5 text-sm text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
                <button
                  type="submit"
                  className="rounded bg-btn-solid px-3 py-1.5 text-xs font-medium text-btn-solid-text"
                >
                  {tCommon("actions.save")}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setRenaming(false);
                    setNameDraft(document.name);
                  }}
                  className="rounded border border-edge bg-card px-3 py-1.5 text-xs text-ink-secondary"
                >
                  {tCommon("actions.cancel")}
                </button>
              </form>
            ) : (
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="text-2xl font-semibold tracking-tight text-ink break-all">
                  {document.name}
                </h1>
                <button
                  type="button"
                  onClick={() => {
                    setNameDraft(document.name);
                    setRenaming(true);
                  }}
                  className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                >
                  {tDocs("list.actions.rename")}
                </button>
              </div>
            )}
            <p className="mt-1.5 text-xs text-ink-secondary">
              {tDocs(`statusDescriptions.${document.verification_status}`)}
            </p>
          </div>

          <DocumentStatusBadge status={document.verification_status} />
        </div>
      </div>

      {/* Document Overview Metadata */}
      <section aria-labelledby="doc-meta-heading" className="space-y-4">
        <h2
          id="doc-meta-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tDocs("details.overviewHeading")}
        </h2>

        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6">
          <dl className="grid grid-cols-1 gap-5 text-xs sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt className="font-medium text-ink-muted">
                {tDocs("details.categoryLabel")}
              </dt>
              <dd className="mt-1 text-sm font-medium text-ink">
                {tDocs(`categories.${document.category}`)}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-muted">
                {tDocs("details.uploadDateLabel")}
              </dt>
              <dd className="mt-1 font-mono text-xs text-ink">
                {formatDate(document.uploaded_at)}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-muted">
                {tDocs("details.fileTypeSizeLabel")}
              </dt>
              <dd className="mt-1 font-mono text-xs text-ink">
                {document.file_type} · {formatDocumentSize(document.size_bytes)}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-muted">
                {tDocs("details.statusLabel")}
              </dt>
              <dd className="mt-1">
                <DocumentStatusBadge status={document.verification_status} />
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="font-medium text-ink-muted">
                {tDocs("details.businessLabel")}
              </dt>
              <dd className="mt-1 text-sm font-medium text-ink">
                {businessName}
              </dd>
            </div>
          </dl>
        </div>
      </section>

      {/* Document Preview */}
      <section aria-labelledby="doc-preview-heading" className="space-y-4">
        <h2
          id="doc-preview-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tDocs("details.previewHeading")}
        </h2>

        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
          {document.preview_data_url ? (
            document.file_type === "PDF" ? (
              <iframe
                src={document.preview_data_url}
                title={document.name}
                className="h-96 w-full rounded border border-edge"
              />
            ) : (
              <div className="flex justify-center rounded border border-edge bg-canvas p-4">
                <object
                  data={document.preview_data_url}
                  type={
                    document.file_type === "PNG" ? "image/png" : "image/jpeg"
                  }
                  aria-label={document.name}
                  className="max-h-96 max-w-full rounded object-contain"
                >
                  <p className="text-xs text-ink-muted">
                    {tDocs("details.previewUnavailable")}
                  </p>
                </object>
              </div>
            )
          ) : document.preview_excerpt ? (
            <div className="space-y-2 rounded border border-edge bg-canvas p-4">
              <p className="text-[11px] font-medium text-ink-muted">
                {tDocs("details.previewMockExcerpt")}
              </p>
              <p className="font-mono text-xs leading-relaxed text-ink">
                {document.preview_excerpt}
              </p>
            </div>
          ) : (
            <p className="text-xs text-ink-muted">
              {tDocs("details.previewUnavailable")}
            </p>
          )}
        </div>
      </section>

      {/* Related Regulatory DNA Genes */}
      <section aria-labelledby="doc-genes-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2
              id="doc-genes-heading"
              className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
            >
              {tDocs("details.genesHeading")}
            </h2>
            <p className="mt-1 text-xs text-ink-secondary">
              {tDocs("details.genesSubtitle")}
            </p>
          </div>

          <div className="flex items-center gap-3">
            {genesSavedNotice && (
              <span className="text-xs font-medium text-status-success-ink">
                {tDocs("details.genesSavedNotice")}
              </span>
            )}
            <button
              type="button"
              onClick={handleSaveGenes}
              className="rounded-md bg-btn-solid px-3.5 py-1.5 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tDocs("details.saveGenesButton")}
            </button>
          </div>
        </div>

        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {GENE_DEFINITIONS.map((def) => {
              const checked = selectedGeneIds.includes(def.gene_id);
              return (
                <label
                  key={def.gene_id}
                  className={`flex cursor-pointer items-center gap-2.5 rounded border px-3 py-2 text-xs transition-colors ${
                    checked
                      ? "border-accent/50 bg-accent-soft/50 font-medium text-accent-ink"
                      : "border-edge bg-canvas text-ink-secondary hover:border-edge-strong"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleGeneId(def.gene_id)}
                    className="h-3.5 w-3.5 accent-accent"
                  />
                  <span className="truncate">
                    {tBusiness(`dna.geneFields.${def.field_key}`)}
                  </span>
                </label>
              );
            })}
          </div>
        </div>
      </section>

      {/* Document Intelligence & Extraction Review */}
      <section aria-labelledby="doc-intel-heading" className="space-y-4">
        <div>
          <h2
            id="doc-intel-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            {tDocs("details.intelligenceHeading")}
          </h2>
          <p className="mt-2 rounded-md border border-edge bg-canvas-muted px-4 py-2.5 text-xs text-ink-secondary">
            {tDocs("details.intelligenceDisclaimer")}
          </p>
        </div>

        {document.extracted_fields.length === 0 ? (
          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
            {tDocs("details.noExtractedFields")}
          </div>
        ) : (
          <div className="space-y-3">
            {document.extracted_fields.map((field) => {
              const targetDef = field.target_gene_id
                ? GENE_DEFINITIONS.find(
                    (g) => g.gene_id === field.target_gene_id
                  )
                : null;
              const fieldLabel = targetDef
                ? tBusiness(`dna.geneFields.${targetDef.field_key}`)
                : field.custom_label ?? field.id;
              const draftVal =
                editedExtracts[field.id] ?? field.extracted_value;

              return (
                <article
                  key={field.id}
                  className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-ink">
                        {fieldLabel}
                      </h3>
                      {field.contradictory && (
                        <span className="rounded border border-status-danger-border bg-status-danger-bg px-2 py-0.5 text-[11px] font-medium text-status-danger-ink">
                          {tDocs("details.contradictoryTag")}
                        </span>
                      )}
                      {field.confirmed_to_dna && (
                        <span className="rounded border border-status-success-border bg-status-success-bg px-2 py-0.5 text-[11px] font-medium text-status-success-ink">
                          {tDocs("details.confirmedTag")}
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-3 text-xs text-ink-muted">
                      <span>
                        {tDocs("details.pageRefLabel")}: {field.page_reference}
                      </span>
                      <span>
                        {tDocs("details.confidenceLabel")}:{" "}
                        {tDocs(`details.confidenceLevels.${field.confidence}`)}{" "}
                        ({Math.round(field.confidence_score * 100)}%)
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                    <div className="flex-1">
                      <label className="block text-[11px] font-medium text-ink-muted">
                        {tDocs("details.editExtractedLabel")}
                        {field.unit ? ` (${field.unit})` : ""}
                      </label>
                      <input
                        type="text"
                        value={draftVal}
                        onChange={(e) =>
                          setEditedExtracts((prev) => ({
                            ...prev,
                            [field.id]: e.target.value,
                          }))
                        }
                        className="mt-1 w-full rounded-md border border-edge bg-card px-3 py-1.5 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                      />
                    </div>

                    <button
                      type="button"
                      disabled={draftVal.trim().length === 0}
                      onClick={() =>
                        confirmExtractedFieldToDna({
                          profileId,
                          documentId: document.id,
                          fieldId: field.id,
                          editedValue: draftVal,
                          editedUnit: field.unit,
                        })
                      }
                      className="shrink-0 rounded-md bg-btn-solid px-3.5 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover disabled:bg-edge-strong disabled:text-ink-muted"
                    >
                      {tDocs("details.confirmToDnaButton")}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
          <h3 className="text-xs font-semibold text-ink">
            {tDocs("details.missingUnreadableHeading")}
          </h3>
          {document.missing_or_unreadable_keys.length === 0 ? (
            <p className="mt-2 text-xs text-ink-muted">
              {tDocs("details.noMissingUnreadable")}
            </p>
          ) : (
            <ul className="mt-2.5 list-disc space-y-1.5 pl-4 text-xs text-status-warning-ink">
              {document.missing_or_unreadable_keys.map((key) => (
                <li key={key}>{tDocs(`details.missingItems.${key}`)}</li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {/* Document History */}
      <section aria-labelledby="doc-history-heading" className="space-y-4">
        <h2
          id="doc-history-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tDocs("details.historyHeading")}
        </h2>

        <ul className="divide-y divide-edge rounded-lg border border-edge bg-card px-5">
          {document.history.map((entry) => (
            <li
              key={entry.id}
              className="flex flex-col gap-1 py-3 text-xs sm:flex-row sm:items-center sm:justify-between"
            >
              <div>
                <span className="font-medium text-ink">
                  {tDocs(`details.historyActions.${entry.action_key}`)}
                </span>
                {entry.detail && (
                  <span className="ml-2 text-ink-secondary">({entry.detail})</span>
                )}
              </div>
              <span className="font-mono text-[11px] text-ink-muted">
                {formatDate(entry.timestamp)}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
