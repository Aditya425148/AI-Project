"use client";

import { useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  DOCUMENT_CATEGORIES,
  DOCUMENT_STATUSES,
  type DocumentCategory,
  type DocumentVerificationStatus,
} from "@/config/documents";
import {
  setActiveBusinessProfile,
  useBusinessStore,
} from "@/lib/businessStore";
import {
  deleteEvidenceDocument,
  renameEvidenceDocument,
  useDocumentsStore,
} from "@/lib/documentsStore";
import { DocumentStatusBadge } from "./DocumentStatusBadge";
import { DocumentUploadZone, formatDocumentSize } from "./DocumentUploadZone";
import { ConflictManagementSection } from "./ConflictManagementSection";
import { DocumentDetailsView } from "./DocumentDetailsView";

interface DocumentsViewProps {
  selectedDocumentId: string | null;
}

export function DocumentsView({ selectedDocumentId }: DocumentsViewProps) {
  const tDocs = useTranslations("documents");
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const { profiles, activeProfileId } = useBusinessStore();
  const { documents, conflicts } = useDocumentsStore();

  const activeProfile =
    profiles.find((p) => p.id === activeProfileId) ?? profiles[0] ?? null;

  const activeProfileIdResolved =
    activeProfile?.id ?? "biz-sahyadri-naturals";
  const businessName =
    activeProfile?.genes["dna.identity.business_name"]?.value ??
    tBusiness("overview.unknownValue");

  const [searchQuery, setSearchQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<
    DocumentCategory | "all"
  >("all");
  const [statusFilter, setStatusFilter] = useState<
    DocumentVerificationStatus | "all"
  >("all");
  const [sortOrder, setSortOrder] = useState<"newest" | "oldest">("newest");
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const profileDocs = useMemo(() => {
    return documents.filter((d) => d.profile_id === activeProfileIdResolved);
  }, [documents, activeProfileIdResolved]);

  const profileConflicts = useMemo(() => {
    return conflicts.filter((c) => c.profile_id === activeProfileIdResolved);
  }, [conflicts, activeProfileIdResolved]);

  const recentDocs = useMemo(() => {
    return [...profileDocs]
      .sort((a, b) => b.uploaded_at.localeCompare(a.uploaded_at))
      .slice(0, 3);
  }, [profileDocs]);

  const filteredDocs = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    const list = profileDocs.filter((doc) => {
      if (categoryFilter !== "all" && doc.category !== categoryFilter) {
        return false;
      }
      if (statusFilter !== "all" && doc.verification_status !== statusFilter) {
        return false;
      }
      if (query && !doc.name.toLowerCase().includes(query)) {
        return false;
      }
      return true;
    });

    return [...list].sort((a, b) =>
      sortOrder === "newest"
        ? b.uploaded_at.localeCompare(a.uploaded_at)
        : a.uploaded_at.localeCompare(b.uploaded_at)
    );
  }, [profileDocs, searchQuery, categoryFilter, statusFilter, sortOrder]);

  if (selectedDocumentId) {
    const selectedDoc =
      documents.find((d) => d.id === selectedDocumentId) ?? null;

    if (!selectedDoc) {
      return (
        <div className="mx-auto w-full max-w-3xl space-y-6">
          <Link
            href="/documents"
            className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
          >
            {tDocs("details.backToDocuments")}
          </Link>
          <div className="rounded-lg border border-edge bg-card p-8 text-center">
            <h1 className="text-lg font-semibold text-ink">
              {tDocs("details.notFoundTitle")}
            </h1>
            <p className="mt-2 text-xs text-ink-secondary">
              {tDocs("details.notFoundSubtitle")}
            </p>
          </div>
        </div>
      );
    }

    const docProfile =
      profiles.find((p) => p.id === selectedDoc.profile_id) ?? activeProfile;
    const docBusinessName =
      docProfile?.genes["dna.identity.business_name"]?.value ??
      tBusiness("overview.unknownValue");

    return (
      <DocumentDetailsView
        key={selectedDoc.id}
        document={selectedDoc}
        profileId={selectedDoc.profile_id}
        businessName={docBusinessName}
      />
    );
  }

  const totalCount = profileDocs.length;
  const verifiedCount = profileDocs.filter(
    (d) => d.verification_status === "verified"
  ).length;
  const pendingCount = profileDocs.filter(
    (d) =>
      d.verification_status === "uploaded" ||
      d.verification_status === "processing" ||
      d.verification_status === "incomplete"
  ).length;
  const conflictingCount = profileDocs.filter(
    (d) => d.verification_status === "conflicting"
  ).length;

  const overviewStats = [
    { label: tDocs("overview.totalDocuments"), value: totalCount },
    { label: tDocs("overview.verifiedDocuments"), value: verifiedCount },
    { label: tDocs("overview.pendingVerification"), value: pendingCount },
    { label: tDocs("overview.conflictingDocuments"), value: conflictingCount },
  ];

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <div className="space-y-3 border-b border-edge pb-4">
        <div>
          <Link
            href="/"
            className="text-xs font-medium text-ink-secondary underline underline-offset-4 hover:text-ink"
          >
            {tCommon("actions.backToHome")}
          </Link>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-ink">
            {tDocs("pageTitle")}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            {tDocs("pageSubtitle")}
          </p>
        </div>

        {profiles.length > 1 && activeProfile && (
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-edge bg-card px-4 py-2.5">
            <label
              htmlFor="docs-profile-switcher"
              className="text-xs font-medium text-ink-secondary"
            >
              {tBusiness("profileBar.activeProfileLabel")}
            </label>
            <select
              id="docs-profile-switcher"
              value={activeProfile.id}
              onChange={(e) => setActiveBusinessProfile(e.target.value)}
              className="rounded border border-edge bg-canvas px-2.5 py-1 text-xs font-medium text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            >
              {profiles.map((prof) => {
                const name =
                  prof.genes["dna.identity.business_name"]?.value ??
                  tBusiness("overview.unknownValue");
                return (
                  <option key={prof.id} value={prof.id}>
                    {name} (v{prof.current_version})
                  </option>
                );
              })}
            </select>
          </div>
        )}
      </div>

      {/* 1. Documents Overview */}
      <section aria-labelledby="docs-overview-heading" className="space-y-5">
        <h2
          id="docs-overview-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tDocs("overview.heading")}
        </h2>

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {overviewStats.map((stat) => (
            <div
              key={stat.label}
              className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5"
            >
              <p className="text-xs font-medium text-ink-muted">{stat.label}</p>
              <p className="mt-2 text-2xl font-semibold text-ink">
                {stat.value}
              </p>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setCategoryFilter("all")}
            className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
              categoryFilter === "all"
                ? "border-accent bg-accent text-on-accent"
                : "border-edge bg-card text-ink-secondary hover:border-edge-strong hover:text-ink"
            }`}
          >
            {tDocs("categories.all")} ({profileDocs.length})
          </button>
          {DOCUMENT_CATEGORIES.map((category) => {
            const count = profileDocs.filter(
              (d) => d.category === category
            ).length;
            const active = categoryFilter === category;
            return (
              <button
                key={category}
                type="button"
                onClick={() => setCategoryFilter(category)}
                className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border-accent bg-accent text-on-accent"
                    : "border-edge bg-card text-ink-secondary hover:border-edge-strong hover:text-ink"
                }`}
              >
                {tDocs(`categories.${category}`)} ({count})
              </button>
            );
          })}
        </div>

        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
          <h3 className="text-xs font-semibold text-ink">
            {tDocs("overview.recentHeading")}
          </h3>
          {recentDocs.length === 0 ? (
            <p className="mt-2 text-xs text-ink-muted">
              {tDocs("overview.emptyRecent")}
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-canvas-muted">
              {recentDocs.map((doc) => (
                <li
                  key={doc.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-2.5 first:pt-1 last:pb-1 text-xs"
                >
                  <div className="min-w-0">
                    <Link
                      href={`/documents?doc=${doc.id}`}
                      className="font-medium text-ink underline-offset-4 hover:underline"
                    >
                      {doc.name}
                    </Link>
                    <span className="ml-2 text-ink-muted">
                      {tDocs(`categories.${doc.category}`)} ·{" "}
                      {doc.uploaded_at.slice(0, 10)}
                    </span>
                  </div>
                  <DocumentStatusBadge status={doc.verification_status} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {/* 2. Upload Documents */}
      <DocumentUploadZone profileId={activeProfileIdResolved} />

      {/* 3. Conflict Management */}
      <ConflictManagementSection
        conflicts={profileConflicts}
        businessName={businessName}
      />

      {/* 4. Document Management List */}
      <section aria-labelledby="docs-list-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2
            id="docs-list-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            {tDocs("list.heading")}
          </h2>
          <span className="text-xs text-ink-muted">
            {tDocs("list.countLabel", { count: filteredDocs.length })}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={tDocs("list.searchPlaceholder")}
            aria-label={tDocs("list.searchPlaceholder")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65 sm:col-span-2 lg:col-span-1"
          />

          <select
            value={categoryFilter}
            onChange={(e) =>
              setCategoryFilter(e.target.value as DocumentCategory | "all")
            }
            aria-label={tDocs("list.columns.category")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="all">{tDocs("categories.all")}</option>
            {DOCUMENT_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {tDocs(`categories.${cat}`)}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(
                e.target.value as DocumentVerificationStatus | "all"
              )
            }
            aria-label={tDocs("list.columns.status")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="all">{tDocs("statuses.all")}</option>
            {DOCUMENT_STATUSES.map((st) => (
              <option key={st} value={st}>
                {tDocs(`statuses.${st}`)}
              </option>
            ))}
          </select>

          <select
            value={sortOrder}
            onChange={(e) =>
              setSortOrder(e.target.value as "newest" | "oldest")
            }
            aria-label={tDocs("list.columns.uploaded")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="newest">{tDocs("list.sortNewest")}</option>
            <option value="oldest">{tDocs("list.sortOldest")}</option>
          </select>
        </div>

        {filteredDocs.length === 0 ? (
          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-10 text-center text-xs text-ink-muted">
            {tDocs("list.empty")}
          </div>
        ) : (
          <ul className="divide-y divide-edge rounded-lg border border-edge bg-card px-5">
            {filteredDocs.map((doc) => {
              const isRenaming = renamingId === doc.id;
              const isDeleting = confirmDeleteId === doc.id;

              return (
                <li key={doc.id} className="py-4 first:pt-3 last:pb-3">
                  <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                    <div className="min-w-0 flex-1">
                      {isRenaming ? (
                        <form
                          onSubmit={(e: FormEvent) => {
                            e.preventDefault();
                            if (renameDraft.trim()) {
                              renameEvidenceDocument(doc.id, renameDraft);
                              setRenamingId(null);
                            }
                          }}
                          className="flex flex-wrap items-center gap-2"
                        >
                          <label
                            htmlFor={`rename-doc-${doc.id}`}
                            className="sr-only"
                          >
                            {tDocs("list.renameLabel")}
                          </label>
                          <input
                            id={`rename-doc-${doc.id}`}
                            type="text"
                            value={renameDraft}
                            onChange={(e) => setRenameDraft(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === "Escape") setRenamingId(null);
                            }}
                            autoFocus
                            className="w-full sm:w-auto sm:min-w-[220px] flex-1 rounded-md border border-edge-active bg-card px-3 py-1.5 text-sm text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                          />
                          <button
                            type="submit"
                            disabled={renameDraft.trim().length === 0}
                            className="rounded-md bg-btn-solid px-3 py-1.5 text-xs font-medium text-btn-solid-text disabled:bg-edge-strong"
                          >
                            {tCommon("actions.save")}
                          </button>
                          <button
                            type="button"
                            onClick={() => setRenamingId(null)}
                            className="rounded-md border border-edge bg-card px-3 py-1.5 text-xs text-ink-secondary"
                          >
                            {tCommon("actions.cancel")}
                          </button>
                        </form>
                      ) : (
                        <div>
                          <div className="flex flex-wrap items-center gap-2.5">
                            <Link
                              href={`/documents?doc=${doc.id}`}
                              className="text-sm font-medium text-ink underline-offset-4 hover:underline"
                            >
                              {doc.name}
                            </Link>
                            <DocumentStatusBadge
                              status={doc.verification_status}
                            />
                          </div>
                          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-muted">
                            <span>{tDocs(`categories.${doc.category}`)}</span>
                            <span className="font-mono">
                              {doc.file_type} ·{" "}
                              {formatDocumentSize(doc.size_bytes)}
                            </span>
                            <span className="font-mono">
                              {doc.uploaded_at.slice(0, 10)}
                            </span>
                          </div>
                        </div>
                      )}
                    </div>

                    {!isRenaming && !isDeleting && (
                      <div className="flex flex-wrap items-center gap-2 shrink-0">
                        <Link
                          href={`/documents?doc=${doc.id}`}
                          className="rounded border border-edge bg-canvas px-2.5 py-1 text-xs font-medium text-ink hover:border-edge-strong hover:bg-canvas-muted"
                        >
                          {tDocs("list.actions.viewDetails")}
                        </Link>
                        <button
                          type="button"
                          onClick={() => {
                            setConfirmDeleteId(null);
                            setRenamingId(doc.id);
                            setRenameDraft(doc.name);
                          }}
                          className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                        >
                          {tDocs("list.actions.rename")}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setRenamingId(null);
                            setConfirmDeleteId(doc.id);
                          }}
                          className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                        >
                          {tDocs("list.actions.delete")}
                        </button>
                      </div>
                    )}
                  </div>

                  {isDeleting && (
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-md border border-edge bg-canvas px-4 py-2.5">
                      <span className="text-xs text-ink">
                        {tDocs("list.deleteConfirmPrompt", { name: doc.name })}
                      </span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            deleteEvidenceDocument(doc.id);
                            setConfirmDeleteId(null);
                          }}
                          className="rounded bg-btn-solid px-3 py-1 text-xs font-medium text-btn-solid-text"
                        >
                          {tDocs("list.actions.confirmDelete")}
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded border border-edge bg-card px-3 py-1 text-xs text-ink-secondary"
                        >
                          {tCommon("actions.cancel")}
                        </button>
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
