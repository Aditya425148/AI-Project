"use client";

import { useTranslations } from "next-intl";
import type {
  DocumentConflictStatus,
  DocumentVerificationStatus,
} from "@/config/documents";

const DOC_STATUS_STYLES: Record<DocumentVerificationStatus, string> = {
  uploaded: "border-status-info-border bg-status-info-bg text-status-info-ink",
  processing: "border-edge bg-canvas text-ink-secondary",
  verified: "border-status-success-border bg-status-success-bg text-status-success-ink",
  incomplete: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
  conflicting: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  rejected: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  expired: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
};

const CONFLICT_STATUS_STYLES: Record<DocumentConflictStatus, string> = {
  open: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  clarification_requested: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
  resolved: "border-status-success-border bg-status-success-bg text-status-success-ink",
};

export function DocumentStatusBadge({
  status,
  showTooltip = true,
}: {
  status: DocumentVerificationStatus;
  showTooltip?: boolean;
}) {
  const tDocs = useTranslations("documents");

  return (
    <span
      title={showTooltip ? tDocs(`statusDescriptions.${status}`) : undefined}
      className={`inline-block shrink-0 rounded border px-2 py-0.5 text-[11px] font-medium ${DOC_STATUS_STYLES[status]}`}
    >
      {tDocs(`statuses.${status}`)}
    </span>
  );
}

export function ConflictStatusBadge({
  status,
}: {
  status: DocumentConflictStatus;
}) {
  const tDocs = useTranslations("documents");

  return (
    <span
      className={`inline-block shrink-0 rounded border px-2 py-0.5 text-[11px] font-medium ${CONFLICT_STATUS_STYLES[status]}`}
    >
      {tDocs(`conflicts.statuses.${status}`)}
    </span>
  );
}
