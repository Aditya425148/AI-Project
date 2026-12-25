"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import { revokeConsentGrant } from "@/lib/businessStore";
import { ConsentStatusBadge } from "./GeneStatusBadge";

interface ConsentSharingSectionProps {
  profile: BusinessProfileRecord;
}

export function ConsentSharingSection({ profile }: ConsentSharingSectionProps) {
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");
  const [confirmRevokeId, setConfirmRevokeId] = useState<string | null>(null);

  return (
    <section
      id="section-consent"
      aria-labelledby="consent-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="consent-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tBusiness("consent.heading")}
        </h2>
        <p className="mt-1 text-sm text-ink-secondary">
          {tBusiness("consent.subtitle")}
        </p>
      </div>

      <p className="rounded-md border border-edge bg-canvas-muted px-4 py-2.5 text-xs text-ink-secondary">
        {tBusiness("consent.frontendNotice")}
      </p>

      {profile.consents.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tBusiness("consent.empty")}
        </div>
      ) : (
        <div className="space-y-3">
          {profile.consents.map((consent) => {
            const isConfirming = confirmRevokeId === consent.id;
            const canRevoke =
              consent.status === "active" || consent.status === "expiring_soon";

            return (
              <article
                key={consent.id}
                className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-ink">
                        {consent.custom_scope ??
                          tBusiness(`consent.scopes.${consent.scope_key}`)}
                      </h3>
                      <ConsentStatusBadge status={consent.status} />
                    </div>
                    <p className="text-xs text-ink-secondary">
                      <span className="font-medium text-ink-muted">
                        {tBusiness("consent.columns.purpose")}:{" "}
                      </span>
                      {tBusiness(`consent.purposes.${consent.purpose_key}`)}
                    </p>
                  </div>

                  {canRevoke && !isConfirming && (
                    <button
                      type="button"
                      onClick={() => setConfirmRevokeId(consent.id)}
                      className="w-fit shrink-0 rounded border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                    >
                      {tBusiness("consent.revokeButton")}
                    </button>
                  )}
                </div>

                <dl className="mt-4 grid grid-cols-1 gap-4 border-t border-canvas-muted pt-3.5 text-xs sm:grid-cols-2">
                  <div>
                    <dt className="font-medium text-ink-muted">
                      {tBusiness("consent.columns.authorized")}
                    </dt>
                    <dd className="mt-1 text-ink">
                      {tBusiness(
                        `consent.authorizedTargets.${consent.authorized_access_key}`
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-medium text-ink-muted">
                      {tBusiness("consent.columns.expiry")}
                    </dt>
                    <dd className="mt-1 font-mono text-ink">
                      {consent.revoked_at
                        ? tBusiness("consent.revokedOn", {
                            date: consent.revoked_at.slice(0, 10),
                          })
                        : consent.expires_at}
                    </dd>
                  </div>
                </dl>

                {isConfirming && (
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-edge bg-canvas px-4 py-2.5">
                    <span className="text-xs text-ink">
                      {tBusiness("consent.confirmRevokePrompt")}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          revokeConsentGrant(profile.id, consent.id);
                          setConfirmRevokeId(null);
                        }}
                        className="rounded bg-btn-solid px-3 py-1 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
                      >
                        {tBusiness("consent.confirmRevokeButton")}
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmRevokeId(null)}
                        className="rounded border border-edge bg-card px-3 py-1 text-xs font-medium text-ink-secondary hover:text-ink"
                      >
                        {tCommon("actions.cancel")}
                      </button>
                    </div>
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
