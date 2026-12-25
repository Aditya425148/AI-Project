"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import type { MockApplicationDraft } from "@/config/complianceReadiness";
import type { EvidenceDocumentRecord } from "@/config/documents";
import { updateMockApplicationDraft } from "@/lib/complianceStore";

interface MockApplicationDraftsSectionProps {
  drafts: MockApplicationDraft[];
  documents: EvidenceDocumentRecord[];
}

export function MockApplicationDraftsSection({
  drafts,
  documents,
}: MockApplicationDraftsSectionProps) {
  const tComp = useTranslations("compliance");
  const tAgents = useTranslations("agents");

  const [editingDraftId, setEditingDraftId] = useState<string | null>(null);
  const [previewDraftId, setPreviewDraftId] = useState<string | null>(null);
  const [fieldEdits, setFieldEdits] = useState<Record<string, string>>({});
  const [savedNoticeId, setSavedNoticeId] = useState<string | null>(null);

  function openEditor(draft: MockApplicationDraft) {
    setPreviewDraftId(null);
    setSavedNoticeId(null);
    const initial: Record<string, string> = {};
    for (const f of draft.fields) {
      initial[f.field_key] = f.value ?? "";
    }
    setFieldEdits(initial);
    setEditingDraftId(draft.id);
  }

  function handleSave(draftId: string, event: FormEvent) {
    event.preventDefault();
    updateMockApplicationDraft(draftId, fieldEdits);
    setSavedNoticeId(draftId);
  }

  return (
    <section
      id="section-drafts"
      aria-labelledby="drafts-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="drafts-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tComp("drafts.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">
          {tComp("drafts.subtitle")}
        </p>
      </div>

      {drafts.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tComp("requirements.empty")}
        </div>
      ) : (
        <div className="space-y-4">
          {drafts.map((draft) => {
          const missingFields = draft.fields.filter((f) => !f.value);
          const populatedFields = draft.fields.filter((f) => Boolean(f.value));
          const supportingDocs = documents.filter((d) =>
            draft.supporting_document_ids.includes(d.id)
          );
          const isEditing = editingDraftId === draft.id;
          const isPreviewing = previewDraftId === draft.id;

          return (
            <article
              key={draft.id}
              className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4"
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded border border-status-warning-border bg-status-warning-bg px-2 py-0.5 text-[11px] font-semibold tracking-wider text-status-warning-ink">
                      {tComp("drafts.mockBadge")}
                    </span>
                    <span className="rounded border border-edge bg-canvas px-2 py-0.5 text-[11px] text-ink-secondary">
                      {tAgents(`items.${draft.department}.name`)}
                    </span>
                    <span
                      className={`rounded border px-2 py-0.5 text-[11px] font-medium ${
                        missingFields.length > 0
                          ? "border-status-warning-border bg-status-warning-bg text-status-warning-ink"
                          : "border-status-success-border bg-status-success-bg text-status-success-ink"
                      }`}
                    >
                      {missingFields.length > 0
                        ? `${tComp("drafts.statuses.needsMissingFields")} (${tComp(
                            "drafts.missingCount",
                            { count: missingFields.length }
                          )})`
                        : tComp("drafts.statuses.readyForPreview")}
                    </span>
                  </div>

                  <h3 className="mt-1.5 text-sm font-semibold text-ink">
                    {tComp(`drafts.items.${draft.translation_key}`)}
                  </h3>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() =>
                      isEditing ? setEditingDraftId(null) : openEditor(draft)
                    }
                    className="rounded border border-edge bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-edge-strong hover:bg-canvas-muted"
                  >
                    {isEditing
                      ? tComp("drafts.actions.closePanel")
                      : tComp("drafts.actions.openDraft")}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingDraftId(null);
                      setPreviewDraftId(isPreviewing ? null : draft.id);
                    }}
                    className="rounded border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                  >
                    {isPreviewing
                      ? tComp("drafts.actions.closePanel")
                      : tComp("drafts.actions.previewDraft")}
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 border-t border-canvas-muted pt-3.5 text-xs sm:grid-cols-3">
                <div>
                  <p className="font-medium text-ink-muted">
                    {tComp("drafts.mappedInfoHeading")}
                  </p>
                  <p className="mt-1 text-ink">
                    {populatedFields.length} / {draft.fields.length}
                  </p>
                </div>
                <div>
                  <p className="font-medium text-ink-muted">
                    {tComp("drafts.missingFieldsHeading")}
                  </p>
                  <p className="mt-1 text-status-warning-ink">
                    {missingFields.length === 0
                      ? tComp("drafts.allFieldsPopulated")
                      : missingFields
                          .map((f) => tComp(`drafts.fields.${f.field_key}`))
                          .join(", ")}
                  </p>
                </div>
                <div>
                  <p className="font-medium text-ink-muted">
                    {tComp("drafts.supportingDocsHeading")}
                  </p>
                  <div className="mt-1 flex flex-wrap gap-x-2 gap-y-1">
                    {supportingDocs.map((doc) => (
                      <Link
                        key={doc.id}
                        href={`/documents?doc=${doc.id}`}
                        className="font-mono text-[11px] text-ink underline underline-offset-2"
                      >
                        {doc.name}
                      </Link>
                    ))}
                  </div>
                </div>
              </div>

              {isEditing && (
                <form
                  onSubmit={(e) => handleSave(draft.id, e)}
                  className="space-y-4 rounded-md border border-edge bg-canvas p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <h4 className="text-xs font-semibold text-ink">
                      {tComp("drafts.editorTitle")} —{" "}
                      <span className="font-mono text-[11px]">
                        {tComp("drafts.mockBadge")}
                      </span>
                    </h4>
                    {savedNoticeId === draft.id && (
                      <span className="text-xs font-medium text-status-success-ink">
                        {tComp("drafts.savedNotice")}
                      </span>
                    )}
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {draft.fields.map((field) => (
                      <div key={field.field_key}>
                        <div className="flex items-center justify-between gap-2">
                          <label className="text-xs font-medium text-ink-secondary">
                            {tComp(`drafts.fields.${field.field_key}`)}
                          </label>
                          {field.source_reference && (
                            <span className="text-[11px] text-ink-muted">
                              {tComp("drafts.sourceRefLabel")}:{" "}
                              {field.source_reference}
                            </span>
                          )}
                        </div>
                        <input
                          type="text"
                          value={fieldEdits[field.field_key] ?? ""}
                          onChange={(e) =>
                            setFieldEdits((prev) => ({
                              ...prev,
                              [field.field_key]: e.target.value,
                            }))
                          }
                          placeholder={tComp("drafts.unknownValue")}
                          className="mt-1 w-full rounded border border-edge bg-card px-3 py-1.5 text-xs text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                        />
                      </div>
                    ))}
                  </div>

                  <div className="flex items-center justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setEditingDraftId(null)}
                      className="rounded border border-edge bg-card px-3 py-1.5 text-xs text-ink-secondary"
                    >
                      {tComp("drafts.actions.closePanel")}
                    </button>
                    <button
                      type="submit"
                      className="rounded bg-btn-solid px-3.5 py-1.5 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
                    >
                      {tComp("drafts.actions.saveDraft")}
                    </button>
                  </div>
                </form>
              )}

              {isPreviewing && (
                <div className="space-y-3 rounded-md border border-edge bg-canvas p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-edge pb-3">
                    <h4 className="text-xs font-semibold text-ink">
                      {tComp("drafts.previewTitle")}
                    </h4>
                    <span className="rounded border border-status-warning-border bg-card px-2 py-0.5 text-[11px] font-semibold text-status-warning-ink">
                      {tComp("drafts.mockBadge")}
                    </span>
                  </div>

                  <p className="text-xs text-status-warning-ink">
                    {tComp("drafts.previewNotice")}
                  </p>

                  <dl className="divide-y divide-edge rounded border border-edge bg-card px-4">
                    {draft.fields.map((field) => (
                      <div
                        key={field.field_key}
                        className="flex flex-col gap-1 py-2.5 text-xs sm:flex-row sm:justify-between sm:gap-4"
                      >
                        <dt className="font-medium text-ink-secondary">
                          {tComp(`drafts.fields.${field.field_key}`)}
                        </dt>
                        <dd className="text-right">
                          <span
                            className={
                              field.value
                                ? "font-medium text-ink"
                                : "italic text-ink-muted"
                            }
                          >
                            {field.value ?? tComp("drafts.unknownValue")}
                          </span>
                          {field.source_reference && (
                            <span className="ml-2 text-[11px] text-ink-muted">
                              ({field.source_reference})
                            </span>
                          )}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}
            </article>
          );
        })}
        </div>
      )}
    </section>
  );
}
