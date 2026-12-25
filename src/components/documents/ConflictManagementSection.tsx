"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { GENE_DEFINITIONS } from "@/config/regulatoryDna";
import type { DocumentConflictRecord } from "@/config/documents";
import {
  requestConflictClarification,
  resolveDocumentConflict,
} from "@/lib/documentsStore";
import { ConflictStatusBadge } from "./DocumentStatusBadge";

interface ConflictManagementSectionProps {
  conflicts: DocumentConflictRecord[];
  businessName: string;
}

export function ConflictManagementSection({
  conflicts,
  businessName,
}: ConflictManagementSectionProps) {
  const tDocs = useTranslations("documents");
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const [clarifyingId, setClarifyingId] = useState<string | null>(null);
  const [clarificationNote, setClarificationNote] = useState("");
  const [resolvingId, setResolvingId] = useState<string | null>(null);
  const [resolutionNote, setResolutionNote] = useState("");

  return (
    <section aria-labelledby="conflicts-heading" className="space-y-4">
      <div>
        <h2
          id="conflicts-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tDocs("conflicts.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">
          {tDocs("conflicts.subtitle")}
        </p>
      </div>

      {conflicts.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tDocs("conflicts.empty")}
        </div>
      ) : (
        <div className="space-y-3">
          {conflicts.map((conflict) => {
            const geneDef = GENE_DEFINITIONS.find(
              (g) => g.gene_id === conflict.gene_id
            );
            const geneLabel = geneDef
              ? tBusiness(`dna.geneFields.${geneDef.field_key}`)
              : conflict.gene_id;

            const isClarifying = clarifyingId === conflict.id;
            const isResolving = resolvingId === conflict.id;
            const isResolved = conflict.status === "resolved";

            return (
              <article
                key={conflict.id}
                className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4"
              >
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-ink">
                        {geneLabel}
                      </h3>
                      <ConflictStatusBadge status={conflict.status} />
                    </div>
                    <p className="mt-1 text-xs text-ink-muted">
                      {tDocs("conflicts.businessLabel")}: {businessName} (
                      <span className="font-mono text-[11px]">
                        {conflict.gene_id}
                      </span>
                      )
                    </p>
                  </div>

                  {!isResolved && !isClarifying && !isResolving && (
                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => {
                          setResolvingId(null);
                          setClarifyingId(conflict.id);
                          setClarificationNote(
                            conflict.clarification_note ?? ""
                          );
                        }}
                        className="rounded border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                      >
                        {tDocs("conflicts.requestClarification")}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setClarifyingId(null);
                          setResolvingId(conflict.id);
                          setResolutionNote("");
                        }}
                        className="rounded border border-edge-strong bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:bg-canvas-muted"
                      >
                        {tDocs("conflicts.markResolved")}
                      </button>
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div className="rounded-md border border-edge bg-canvas p-3.5 text-xs space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-ink-muted">
                        {tDocs("conflicts.valueALabel")}
                      </span>
                      <span className="text-[11px] text-ink-muted">
                        {tDocs("conflicts.pageLabel")}: {conflict.page_a}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-ink">
                      {conflict.value_a}
                    </p>
                    <Link
                      href={`/documents?doc=${conflict.document_a_id}`}
                      className="inline-block text-[11px] font-medium text-ink underline underline-offset-2"
                    >
                      {conflict.document_a_name} — {tDocs("conflicts.openDocument")}
                    </Link>
                  </div>

                  <div className="rounded-md border border-edge bg-canvas p-3.5 text-xs space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-ink-muted">
                        {tDocs("conflicts.valueBLabel")}
                      </span>
                      <span className="text-[11px] text-ink-muted">
                        {tDocs("conflicts.pageLabel")}: {conflict.page_b}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-ink">
                      {conflict.value_b}
                    </p>
                    <Link
                      href={`/documents?doc=${conflict.document_b_id}`}
                      className="inline-block text-[11px] font-medium text-ink underline underline-offset-2"
                    >
                      {conflict.document_b_name} — {tDocs("conflicts.openDocument")}
                    </Link>
                  </div>
                </div>

                {conflict.clarification_note && !isClarifying && (
                  <p className="rounded border border-status-warning-border bg-status-warning-bg px-3.5 py-2 text-xs text-status-warning-ink">
                    {tDocs("conflicts.clarificationSaved")}:{" "}
                    {conflict.clarification_note}
                  </p>
                )}

                {conflict.resolved_note && isResolved && (
                  <p className="rounded border border-status-success-border bg-status-success-bg px-3.5 py-2 text-xs text-status-success-ink">
                    {conflict.resolved_note}
                  </p>
                )}

                {isClarifying && (
                  <form
                    onSubmit={(e: FormEvent) => {
                      e.preventDefault();
                      requestConflictClarification(
                        conflict.id,
                        clarificationNote
                      );
                      setClarifyingId(null);
                    }}
                    className="space-y-2.5 rounded-md border border-edge bg-canvas p-3.5"
                  >
                    <input
                      type="text"
                      value={clarificationNote}
                      onChange={(e) => setClarificationNote(e.target.value)}
                      placeholder={tDocs("conflicts.clarificationPlaceholder")}
                      className="w-full rounded border border-edge bg-card px-3 py-1.5 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                    />
                    <div className="flex items-center gap-2">
                      <button
                        type="submit"
                        className="rounded bg-btn-solid px-3 py-1 text-xs font-medium text-btn-solid-text"
                      >
                        {tDocs("conflicts.submitClarification")}
                      </button>
                      <button
                        type="button"
                        onClick={() => setClarifyingId(null)}
                        className="rounded border border-edge bg-card px-3 py-1 text-xs text-ink-secondary"
                      >
                        {tCommon("actions.cancel")}
                      </button>
                    </div>
                  </form>
                )}

                {isResolving && (
                  <form
                    onSubmit={(e: FormEvent) => {
                      e.preventDefault();
                      resolveDocumentConflict(conflict.id, resolutionNote);
                      setResolvingId(null);
                    }}
                    className="space-y-2.5 rounded-md border border-edge bg-canvas p-3.5"
                  >
                    <p className="text-xs font-medium text-ink">
                      {tDocs("conflicts.confirmResolvePrompt")}
                    </p>
                    <input
                      type="text"
                      value={resolutionNote}
                      onChange={(e) => setResolutionNote(e.target.value)}
                      placeholder={tDocs("conflicts.resolutionNotePlaceholder")}
                      className="w-full rounded border border-edge bg-card px-3 py-1.5 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                    />
                    <div className="flex items-center gap-2">
                      <button
                        type="submit"
                        className="rounded bg-btn-solid px-3 py-1 text-xs font-medium text-btn-solid-text"
                      >
                        {tDocs("conflicts.confirmResolveButton")}
                      </button>
                      <button
                        type="button"
                        onClick={() => setResolvingId(null)}
                        className="rounded border border-edge bg-card px-3 py-1 text-xs text-ink-secondary"
                      >
                        {tCommon("actions.cancel")}
                      </button>
                    </div>
                  </form>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
