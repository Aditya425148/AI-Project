"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { BUSINESS_CATEGORIES } from "@/config/categories";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import { setActiveBusinessProfile } from "@/lib/businessStore";

interface BusinessAssociationSectionProps {
  profiles: BusinessProfileRecord[];
  activeProfileId: string | null;
}

export function BusinessAssociationSection({
  profiles,
  activeProfileId,
}: BusinessAssociationSectionProps) {
  const tProfile = useTranslations("profile");
  const tBusiness = useTranslations("myBusiness");
  const tCategories = useTranslations("categories");

  const resolvedActiveId = activeProfileId ?? profiles[0]?.id ?? null;

  return (
    <section
      id="section-businesses"
      aria-labelledby="business-assoc-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="business-assoc-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tProfile("businesses.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">
          {tProfile("businesses.subtitle")}
        </p>
      </div>

      {profiles.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 text-center space-y-3">
          <p className="text-xs text-ink-muted">
            {tProfile("businesses.empty")}
          </p>
          <Link
            href="/my-business"
            className="inline-block rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text"
          >
            {tProfile("businesses.createInMyBusiness")}
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {profiles.map((prof) => {
            const isActive = prof.id === resolvedActiveId;
            const businessName =
              prof.genes["dna.identity.business_name"]?.value ??
              tBusiness("overview.unknownValue");
            const cat = BUSINESS_CATEGORIES.find(
              (c) => c.id === prof.industry_category_id
            );
            const categoryLabel = cat
              ? tCategories(`items.${cat.translationKey}`)
              : tBusiness("overview.unknownValue");

            return (
              <article
                key={prof.id}
                className={`rounded-lg border bg-card p-5 space-y-4 ${
                  isActive ? "border-accent/50" : "border-edge"
                }`}
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-ink">
                        {businessName}
                      </h3>
                      {isActive && (
                        <span className="rounded border border-status-success-border bg-status-success-bg px-2 py-0.5 text-[11px] font-medium text-status-success-ink">
                          {tProfile("businesses.activeTag")}
                        </span>
                      )}
                      <span className="font-mono text-[11px] text-ink-muted">
                        v{prof.current_version}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-ink-secondary">
                      {categoryLabel}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    {!isActive && (
                      <button
                        type="button"
                        onClick={() => setActiveBusinessProfile(prof.id)}
                        className="rounded border border-edge-strong bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:bg-canvas-muted"
                      >
                        {tProfile("businesses.switchButton")}
                      </button>
                    )}
                    <Link
                      href="/my-business"
                      onClick={() => {
                        if (!isActive) setActiveBusinessProfile(prof.id);
                      }}
                      className="rounded border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
                    >
                      {tProfile("businesses.openButton")}
                    </Link>
                  </div>
                </div>

                <dl className="grid grid-cols-1 gap-4 border-t border-canvas-muted pt-3.5 text-xs sm:grid-cols-2">
                  <div>
                    <dt className="font-medium text-ink-muted">
                      {tProfile("businesses.roleLabel")}
                    </dt>
                    <dd className="mt-1 text-ink">
                      {tProfile("businesses.defaultRole")}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-medium text-ink-muted">
                      {tProfile("businesses.permissionsLabel")}
                    </dt>
                    <dd className="mt-1 text-ink-secondary">
                      {tProfile("businesses.defaultPermissions")}
                    </dd>
                  </div>
                </dl>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
