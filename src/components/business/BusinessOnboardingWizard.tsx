"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import {
  BUSINESS_CATEGORIES,
  type BusinessCategoryId,
} from "@/config/categories";
import {
  OPERATING_STATUS_VALUES,
  type BusinessOperatingStatus,
} from "@/config/regulatoryDna";
import { createBusinessProfile } from "@/lib/businessStore";
import { formatUnitLabel } from "@/lib/formatters";

const STEP_KEYS = ["identity", "operations", "financial", "review"] as const;

interface BusinessOnboardingWizardProps {
  hasExistingProfiles: boolean;
  onCancel: () => void;
  onCreated: () => void;
}

export function BusinessOnboardingWizard({
  hasExistingProfiles,
  onCancel,
  onCreated,
}: BusinessOnboardingWizardProps) {
  const tBusiness = useTranslations("myBusiness");
  const tCategories = useTranslations("categories");
  const tCommon = useTranslations("common");

  const [stepIndex, setStepIndex] = useState(0);
  const [industryCategoryId, setIndustryCategoryId] =
    useState<BusinessCategoryId>("food-and-beverage");
  const [operatingStatus, setOperatingStatus] =
    useState<BusinessOperatingStatus>("active");
  const [values, setValues] = useState<Record<string, string>>({});

  function updateField(geneId: string, val: string) {
    setValues((prev) => ({ ...prev, [geneId]: val }));
  }

  function handleCreate() {
    createBusinessProfile({
      industry_category_id: industryCategoryId,
      operating_status: operatingStatus,
      initialValues: values,
    });
    onCreated();
  }

  const currentStepKey = STEP_KEYS[stepIndex];
  const selectedIndustry = BUSINESS_CATEGORIES.find(
    (c) => c.id === industryCategoryId
  );

  const reviewRows = [
    {
      label: tBusiness("dna.geneFields.businessName"),
      value: values["dna.identity.business_name"]?.trim() || null,
    },
    {
      label: tBusiness("onboarding.fields.industryCategory"),
      value: selectedIndustry
        ? tCategories(`items.${selectedIndustry.translationKey}`)
        : null,
    },
    {
      label: tBusiness("dna.geneFields.legalStructure"),
      value: values["dna.identity.legal_structure"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.ownershipDetails"),
      value: values["dna.identity.ownership_details"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.registrationInfo"),
      value: values["dna.identity.registration_info"]?.trim() || null,
    },
    {
      label: tBusiness("onboarding.fields.operatingStatus"),
      value: tBusiness(`operatingStatuses.${operatingStatus}`),
    },
    {
      label: tBusiness("dna.geneFields.businessActivities"),
      value: values["dna.operational.business_activities"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.locationPremises"),
      value: values["dna.operational.location_premises"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.employeeCount"),
      value: values["dna.operational.employee_count"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.productionCapacity"),
      value: values["dna.operational.production_capacity"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.annualTurnover"),
      value: values["dna.financial.annual_turnover"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.investment"),
      value: values["dna.financial.investment"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.reportingPeriod"),
      value: values["dna.financial.reporting_period"]?.trim() || null,
    },
    {
      label: tBusiness("dna.geneFields.existingRegistrations"),
      value: values["dna.regulatory.existing_registrations"]?.trim() || null,
    },
  ];

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-edge pb-5">
        <div>
          <span className="text-xs font-medium text-ink-muted">
            {tBusiness("onboarding.stepIndicator", {
              step: stepIndex + 1,
              total: STEP_KEYS.length,
            })}
          </span>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-ink">
            {hasExistingProfiles
              ? tBusiness("onboarding.createHeading")
              : tBusiness("onboarding.emptyHeading")}
          </h1>
          <p className="mt-1 text-sm text-ink-secondary">
            {tBusiness("onboarding.emptySubtitle")}
          </p>
        </div>

        {hasExistingProfiles && (
          <button
            type="button"
            onClick={onCancel}
            className="rounded border border-edge bg-card px-3 py-1.5 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
          >
            {tBusiness("onboarding.cancelCreate")}
          </button>
        )}
      </div>

      <div className="grid grid-cols-4 gap-2">
        {STEP_KEYS.map((key, idx) => (
          <div
            key={key}
            className={`h-1.5 rounded-full ${
              idx <= stepIndex ? "bg-btn-solid" : "bg-edge"
            }`}
          />
        ))}
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-6">
        <div>
          <h2 className="text-base font-semibold text-ink">
            {tBusiness(`onboarding.steps.${currentStepKey}.title`)}
          </h2>
          <p className="mt-1 text-xs text-ink-secondary">
            {tBusiness(`onboarding.steps.${currentStepKey}.description`)}
          </p>
        </div>

        {stepIndex === 0 && (
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("dna.geneFields.businessName")}
              </label>
              <input
                type="text"
                value={values["dna.identity.business_name"] ?? ""}
                onChange={(e) =>
                  updateField("dna.identity.business_name", e.target.value)
                }
                placeholder={tBusiness("onboarding.placeholders.businessName")}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tBusiness("onboarding.fields.industryCategory")}
                </label>
                <select
                  value={industryCategoryId}
                  onChange={(e) =>
                    setIndustryCategoryId(e.target.value as BusinessCategoryId)
                  }
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                >
                  {BUSINESS_CATEGORIES.map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {tCategories(`items.${cat.translationKey}`)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tBusiness("dna.geneFields.legalStructure")}
                </label>
                <input
                  type="text"
                  value={values["dna.identity.legal_structure"] ?? ""}
                  onChange={(e) =>
                    updateField("dna.identity.legal_structure", e.target.value)
                  }
                  placeholder={tBusiness(
                    "onboarding.placeholders.legalStructure"
                  )}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("dna.geneFields.ownershipDetails")}
              </label>
              <input
                type="text"
                value={values["dna.identity.ownership_details"] ?? ""}
                onChange={(e) =>
                  updateField("dna.identity.ownership_details", e.target.value)
                }
                placeholder={tBusiness(
                  "onboarding.placeholders.ownershipDetails"
                )}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("dna.geneFields.registrationInfo")}
              </label>
              <input
                type="text"
                value={values["dna.identity.registration_info"] ?? ""}
                onChange={(e) =>
                  updateField("dna.identity.registration_info", e.target.value)
                }
                placeholder={tBusiness(
                  "onboarding.placeholders.registrationInfo"
                )}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>
          </div>
        )}

        {stepIndex === 1 && (
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("onboarding.fields.operatingStatus")}
              </label>
              <select
                value={operatingStatus}
                onChange={(e) =>
                  setOperatingStatus(e.target.value as BusinessOperatingStatus)
                }
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              >
                {OPERATING_STATUS_VALUES.map((st) => (
                  <option key={st} value={st}>
                    {tBusiness(`operatingStatuses.${st}`)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("dna.geneFields.businessActivities")}
              </label>
              <textarea
                rows={2}
                value={values["dna.operational.business_activities"] ?? ""}
                onChange={(e) =>
                  updateField(
                    "dna.operational.business_activities",
                    e.target.value
                  )
                }
                placeholder={tBusiness(
                  "onboarding.placeholders.businessActivities"
                )}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("dna.geneFields.locationPremises")}
              </label>
              <input
                type="text"
                value={values["dna.operational.location_premises"] ?? ""}
                onChange={(e) =>
                  updateField(
                    "dna.operational.location_premises",
                    e.target.value
                  )
                }
                placeholder={tBusiness(
                  "onboarding.placeholders.locationPremises"
                )}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tBusiness("dna.geneFields.employeeCount")}
                </label>
                <input
                  type="text"
                  value={values["dna.operational.employee_count"] ?? ""}
                  onChange={(e) =>
                    updateField("dna.operational.employee_count", e.target.value)
                  }
                  placeholder={tBusiness(
                    "onboarding.placeholders.employeeCount"
                  )}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tBusiness("dna.geneFields.productionCapacity")}
                </label>
                <input
                  type="text"
                  value={values["dna.operational.production_capacity"] ?? ""}
                  onChange={(e) =>
                    updateField(
                      "dna.operational.production_capacity",
                      e.target.value
                    )
                  }
                  placeholder={tBusiness(
                    "onboarding.placeholders.productionCapacity"
                  )}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>
            </div>
          </div>
        )}

        {stepIndex === 2 && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tBusiness("dna.geneFields.annualTurnover")} (
                  {formatUnitLabel("INR Lakhs", tCommon)})
                </label>
                <input
                  type="text"
                  value={values["dna.financial.annual_turnover"] ?? ""}
                  onChange={(e) =>
                    updateField("dna.financial.annual_turnover", e.target.value)
                  }
                  placeholder={tBusiness(
                    "onboarding.placeholders.annualTurnover"
                  )}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-ink-secondary">
                  {tBusiness("dna.geneFields.investment")} (
                  {formatUnitLabel("INR Lakhs", tCommon)})
                </label>
                <input
                  type="text"
                  value={values["dna.financial.investment"] ?? ""}
                  onChange={(e) =>
                    updateField("dna.financial.investment", e.target.value)
                  }
                  placeholder={tBusiness("onboarding.placeholders.investment")}
                  className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("dna.geneFields.reportingPeriod")}
              </label>
              <input
                type="text"
                value={values["dna.financial.reporting_period"] ?? ""}
                onChange={(e) =>
                  updateField("dna.financial.reporting_period", e.target.value)
                }
                placeholder={tBusiness(
                  "onboarding.placeholders.reportingPeriod"
                )}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tBusiness("dna.geneFields.existingRegistrations")}
              </label>
              <input
                type="text"
                value={values["dna.regulatory.existing_registrations"] ?? ""}
                onChange={(e) =>
                  updateField(
                    "dna.regulatory.existing_registrations",
                    e.target.value
                  )
                }
                placeholder={tBusiness(
                  "onboarding.placeholders.existingRegistrations"
                )}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>
          </div>
        )}

        {stepIndex === 3 && (
          <div className="space-y-4">
            <p className="rounded border border-edge bg-canvas px-3.5 py-2.5 text-xs text-ink-secondary">
              {tBusiness("onboarding.reviewNote")}
            </p>

            <dl className="divide-y divide-canvas-muted rounded-md border border-edge px-4">
              {reviewRows.map((row) => (
                <div
                  key={row.label}
                  className="flex flex-col gap-1 py-2.5 text-xs sm:flex-row sm:justify-between sm:gap-4"
                >
                  <dt className="font-medium text-ink-muted">{row.label}</dt>
                  <dd
                    className={
                      row.value
                        ? "font-medium text-ink"
                        : "italic text-ink-muted"
                    }
                  >
                    {row.value ?? tBusiness("overview.unknownValue")}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-edge pt-5">
          <button
            type="button"
            disabled={stepIndex === 0}
            onClick={() => setStepIndex((prev) => Math.max(0, prev - 1))}
            className="rounded-md border border-edge bg-card px-3.5 py-2 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
          >
            {tBusiness("onboarding.previousStep")}
          </button>

          {stepIndex < STEP_KEYS.length - 1 ? (
            <button
              type="button"
              onClick={() =>
                setStepIndex((prev) => Math.min(STEP_KEYS.length - 1, prev + 1))
              }
              className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tBusiness("onboarding.nextStep")}
            </button>
          ) : (
            <button
              type="button"
              onClick={handleCreate}
              className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tBusiness("onboarding.createButton")}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
