"use client";

import { useTranslations } from "next-intl";
import { BUSINESS_CATEGORIES } from "@/config/categories";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import { computeProfileCompletion } from "@/lib/businessStore";

interface BusinessOverviewSectionProps {
  profile: BusinessProfileRecord;
}

export function BusinessOverviewSection({
  profile,
}: BusinessOverviewSectionProps) {
  const tBusiness = useTranslations("myBusiness");
  const tCategories = useTranslations("categories");

  const industryCategory = BUSINESS_CATEGORIES.find(
    (c) => c.id === profile.industry_category_id
  );
  const industryLabel = industryCategory
    ? tCategories(`items.${industryCategory.translationKey}`)
    : tBusiness("overview.unknownValue");

  const completion = computeProfileCompletion(profile);

  const getGeneDisplayValue = (geneId: string) => {
    const val = profile.genes[geneId]?.value;
    return val && val.trim().length > 0 ? val : null;
  };

  const overviewItems = [
    {
      label: tBusiness("overview.businessName"),
      value: getGeneDisplayValue("dna.identity.business_name"),
    },
    {
      label: tBusiness("overview.industryType"),
      value: industryLabel,
    },
    {
      label: tBusiness("overview.legalStructure"),
      value: getGeneDisplayValue("dna.identity.legal_structure"),
    },
    {
      label: tBusiness("overview.registrationInfo"),
      value: getGeneDisplayValue("dna.identity.registration_info"),
    },
    {
      label: tBusiness("overview.location"),
      value: getGeneDisplayValue("dna.operational.location_premises"),
    },
    {
      label: tBusiness("overview.operatingStatus"),
      value: tBusiness(`operatingStatuses.${profile.operating_status}`),
    },
  ];

  return (
    <section
      id="section-overview"
      aria-labelledby="overview-heading"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2
          id="overview-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tBusiness("overview.heading")}
        </h2>
        <span className="rounded border border-edge bg-card px-2.5 py-1 font-mono text-xs font-medium text-ink">
          {tBusiness("overview.dnaVersion")}: v{profile.current_version}
        </span>
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6">
        <dl className="grid grid-cols-1 gap-x-8 gap-y-5 sm:grid-cols-2 lg:grid-cols-3">
          {overviewItems.map((item) => (
            <div key={item.label}>
              <dt className="text-xs font-medium text-ink-muted">
                {item.label}
              </dt>
              <dd
                className={`mt-1 text-sm ${
                  item.value ? "font-medium text-ink" : "italic text-ink-muted"
                }`}
              >
                {item.value ?? tBusiness("overview.unknownValue")}
              </dd>
            </div>
          ))}
        </dl>

        <div className="mt-6 border-t border-canvas-muted pt-5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-medium text-ink-secondary">
              {tBusiness("overview.completionStatus")}
            </span>
            <span className="text-ink">
              {tBusiness("overview.completionDetail", {
                populated: completion.populated,
                total: completion.total,
                percentage: completion.percentage,
              })}
            </span>
          </div>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-canvas-muted">
            <div
              className="h-full bg-btn-solid transition-all"
              style={{ width: `${completion.percentage}%` }}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
