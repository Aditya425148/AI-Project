"use client";

import { useTranslations } from "next-intl";
import type {
  ConsentStatus,
  GeneVerificationStatus,
} from "@/config/regulatoryDna";

const GENE_STATUS_STYLES: Record<GeneVerificationStatus, string> = {
  corroborated: "border-status-success-border bg-status-success-bg text-status-success-ink",
  user_reported: "border-status-info-border bg-status-info-bg text-status-info-ink",
  incomplete: "border-edge bg-canvas text-ink-secondary",
  conflicting: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  stale: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
};

const CONSENT_STATUS_STYLES: Record<ConsentStatus, string> = {
  active: "border-status-success-border bg-status-success-bg text-status-success-ink",
  expiring_soon: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
  revoked: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  expired: "border-edge bg-canvas text-ink-secondary",
};

export function GeneStatusBadge({
  status,
}: {
  status: GeneVerificationStatus;
}) {
  const tBusiness = useTranslations("myBusiness");

  return (
    <span
      className={`inline-block shrink-0 rounded border px-2 py-0.5 text-[11px] font-medium ${GENE_STATUS_STYLES[status]}`}
    >
      {tBusiness(`dna.geneStatuses.${status}`)}
    </span>
  );
}

export function ConsentStatusBadge({ status }: { status: ConsentStatus }) {
  const tBusiness = useTranslations("myBusiness");

  return (
    <span
      className={`inline-block shrink-0 rounded border px-2 py-0.5 text-[11px] font-medium ${CONSENT_STATUS_STYLES[status]}`}
    >
      {tBusiness(`consent.statuses.${status}`)}
    </span>
  );
}
