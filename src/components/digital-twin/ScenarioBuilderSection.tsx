"use client";

import { useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import {
  PREMISES_MODES,
  createBaselineProposedChanges,
  type DigitalTwinScenario,
  type PremisesTransitionMode,
  type ScenarioProposedChanges,
} from "@/config/digitalTwin";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import { getScenarioDisplay } from "@/lib/digitalTwinDisplay";

interface ScenarioBuilderSectionProps {
  profile: BusinessProfileRecord;
  scenario: DigitalTwinScenario | null;
  isCreatingNew: boolean;
  onSaveScenario: (payload: {
    title: string;
    description: string;
    proposedChanges: ScenarioProposedChanges;
    evaluateNow: boolean;
  }) => void;
  onCancelNew: () => void;
}

export function ScenarioBuilderSection({
  profile,
  scenario,
  isCreatingNew,
  onSaveScenario,
  onCancelNew,
}: ScenarioBuilderSectionProps) {
  const tTwin = useTranslations("digitalTwin");
  const tCommon = useTranslations("common");

  const initialDisplay =
    !isCreatingNew && scenario
      ? getScenarioDisplay(scenario, tTwin)
      : { title: "", description: "" };

  const initialChanges: ScenarioProposedChanges =
    !isCreatingNew && scenario
      ? scenario.proposed_changes
      : createBaselineProposedChanges(profile);

  const [title, setTitle] = useState(initialDisplay.title);
  const [description, setDescription] = useState(initialDisplay.description);
  const [changes, setChanges] =
    useState<ScenarioProposedChanges>(initialChanges);

  function updateChange<K extends keyof ScenarioProposedChanges>(
    key: K,
    value: ScenarioProposedChanges[K]
  ) {
    setChanges((prev) => ({ ...prev, [key]: value }));
  }

  function handleDiscard() {
    setTitle(initialDisplay.title);
    setDescription(initialDisplay.description);
    setChanges(initialChanges);
  }

  function handleSubmit(evaluateNow: boolean, event?: FormEvent) {
    if (event) event.preventDefault();
    const resolvedTitle =
      title.trim() ||
      (isCreatingNew
        ? `${tTwin("builder.headingNew")}`
        : initialDisplay.title);
    onSaveScenario({
      title: resolvedTitle,
      description,
      proposedChanges: changes,
      evaluateNow,
    });
  }

  const baselineHint = (geneId: string) => {
    const val = profile.genes[geneId]?.value;
    return tTwin("builder.baselineHint", {
      value: val ?? tTwin("overview.unknownValue"),
    });
  };

  return (
    <section aria-labelledby="scenario-builder-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2
            id="scenario-builder-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            {isCreatingNew
              ? tTwin("builder.headingNew")
              : tTwin("builder.headingEdit")}
          </h2>
          <span className="rounded border border-status-warning-border bg-status-warning-bg px-2 py-0.5 text-[11px] font-medium text-status-warning-ink">
            {tTwin("builder.hypotheticalBadge")}
          </span>
        </div>

        {isCreatingNew && (
          <button
            type="button"
            onClick={onCancelNew}
            className="rounded border border-edge bg-card px-2.5 py-1 text-xs font-medium text-ink-secondary hover:text-ink"
          >
            {tCommon("actions.cancel")}
          </button>
        )}
      </div>

      <form
        onSubmit={(event) => handleSubmit(true, event)}
        className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-6"
      >
        <div className="grid grid-cols-1 gap-4">
          <div>
            <label className="block text-xs font-medium text-ink-secondary">
              {tTwin("builder.titleLabel")}
            </label>
            <input
              type="text"
              required={isCreatingNew}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={tTwin("builder.titlePlaceholder")}
              className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-ink-secondary">
              {tTwin("builder.descriptionLabel")}
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder={tTwin("builder.descriptionPlaceholder")}
              className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>
        </div>

        <div className="border-t border-canvas-muted pt-5 space-y-4">
          <h3 className="text-xs font-semibold text-ink">
            {tTwin("builder.financialHeading")}
          </h3>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <div className="flex items-center justify-between gap-2">
                <label className="text-xs font-medium text-ink-secondary">
                  {tTwin("builder.fields.annualTurnover")}
                </label>
                <span className="text-[11px] text-ink-muted">
                  {baselineHint("dna.financial.annual_turnover")}
                </span>
              </div>
              <input
                type="text"
                value={changes.annual_turnover ?? ""}
                onChange={(e) =>
                  updateChange("annual_turnover", e.target.value || null)
                }
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div>
              <div className="flex items-center justify-between gap-2">
                <label className="text-xs font-medium text-ink-secondary">
                  {tTwin("builder.fields.investment")}
                </label>
                <span className="text-[11px] text-ink-muted">
                  {baselineHint("dna.financial.investment")}
                </span>
              </div>
              <input
                type="text"
                value={changes.investment ?? ""}
                onChange={(e) =>
                  updateChange("investment", e.target.value || null)
                }
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>
          </div>
        </div>

        <div className="border-t border-canvas-muted pt-5 space-y-4">
          <h3 className="text-xs font-semibold text-ink">
            {tTwin("builder.operationalHeading")}
          </h3>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <div className="flex items-center justify-between gap-2">
                <label className="text-xs font-medium text-ink-secondary">
                  {tTwin("builder.fields.productionCapacity")}
                </label>
                <span className="text-[11px] text-ink-muted">
                  {baselineHint("dna.operational.production_capacity")}
                </span>
              </div>
              <input
                type="text"
                value={changes.production_capacity ?? ""}
                onChange={(e) =>
                  updateChange("production_capacity", e.target.value || null)
                }
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>

            <div>
              <div className="flex items-center justify-between gap-2">
                <label className="text-xs font-medium text-ink-secondary">
                  {tTwin("builder.fields.employeeCount")}
                </label>
                <span className="text-[11px] text-ink-muted">
                  {baselineHint("dna.operational.employee_count")}
                </span>
              </div>
              <input
                type="text"
                value={changes.employee_count ?? ""}
                onChange={(e) =>
                  updateChange("employee_count", e.target.value || null)
                }
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tTwin("builder.fields.premisesMode")}
              </label>
              <select
                value={changes.premises_mode}
                onChange={(e) => {
                  const nextMode = e.target.value as PremisesTransitionMode;
                  setChanges((prev) => ({
                    ...prev,
                    premises_mode: nextMode,
                    additional_locations_count:
                      nextMode === "add_location"
                        ? Math.max(1, prev.additional_locations_count)
                        : 0,
                  }));
                }}
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              >
                {PREMISES_MODES.map((mode) => (
                  <option key={mode} value={mode}>
                    {tTwin(`builder.premisesModes.${mode}`)}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary">
                {tTwin("builder.fields.additionalLocations")}
              </label>
              <input
                type="number"
                min={0}
                max={50}
                value={changes.additional_locations_count}
                onChange={(e) =>
                  updateChange(
                    "additional_locations_count",
                    Math.max(0, Number.parseInt(e.target.value || "0", 10) || 0)
                  )
                }
                className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
              />
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between gap-2">
              <label className="text-xs font-medium text-ink-secondary">
                {tTwin("builder.fields.locationPremises")}
              </label>
              <span className="text-[11px] text-ink-muted">
                {baselineHint("dna.operational.location_premises")}
              </span>
            </div>
            <input
              type="text"
              value={changes.location_premises ?? ""}
              onChange={(e) =>
                updateChange("location_premises", e.target.value || null)
              }
              className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>

          <div>
            <div className="flex items-center justify-between gap-2">
              <label className="text-xs font-medium text-ink-secondary">
                {tTwin("builder.fields.businessActivities")}
              </label>
              <span className="text-[11px] text-ink-muted">
                {baselineHint("dna.operational.business_activities")}
              </span>
            </div>
            <textarea
              rows={2}
              value={changes.business_activities ?? ""}
              onChange={(e) =>
                updateChange("business_activities", e.target.value || null)
              }
              className="mt-1.5 w-full rounded-md border border-edge bg-card px-3.5 py-2 text-sm text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-edge pt-5">
          <button
            type="button"
            onClick={handleDiscard}
            className="rounded-md border border-edge bg-card px-3.5 py-2 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
          >
            {tTwin("builder.actions.discardChanges")}
          </button>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleSubmit(false)}
              className="rounded-md border border-edge-strong bg-canvas px-3.5 py-2 text-xs font-medium text-ink hover:bg-canvas-muted"
            >
              {tTwin("builder.actions.saveDraft")}
            </button>
            <button
              type="submit"
              className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tTwin("builder.actions.saveAndEvaluate")}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
