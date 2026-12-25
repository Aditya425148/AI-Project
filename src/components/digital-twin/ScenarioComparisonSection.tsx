"use client";

import { useTranslations } from "next-intl";
import type { DigitalTwinScenario } from "@/config/digitalTwin";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import { getScenarioDisplay } from "@/lib/digitalTwinDisplay";
import { formatUnitLabel } from "@/lib/formatters";

interface ScenarioComparisonSectionProps {
  profile: BusinessProfileRecord;
  scenarios: DigitalTwinScenario[];
  selectedCompareIds: string[];
  onToggleCompareId: (scenarioId: string) => void;
}

export function ScenarioComparisonSection({
  profile,
  scenarios,
  selectedCompareIds,
  onToggleCompareId,
}: ScenarioComparisonSectionProps) {
  const tTwin = useTranslations("digitalTwin");
  const tBusiness = useTranslations("myBusiness");
  const tCommon = useTranslations("common");

  const comparedScenarios = scenarios.filter((s) =>
    selectedCompareIds.includes(s.id)
  );

  const baselineVal = (geneId: string, withUnit = false) => {
    const gene = profile.genes[geneId];
    if (!gene || !gene.value) return null;
    const unitLabel = formatUnitLabel(gene.unit, tCommon);
    return withUnit && unitLabel ? `${gene.value} ${unitLabel}` : gene.value;
  };

  const baselineTurnover = baselineVal("dna.financial.annual_turnover", true);
  const baselineInvestment = baselineVal("dna.financial.investment", true);
  const baselineCapacity = baselineVal(
    "dna.operational.production_capacity",
    true
  );
  const baselineLocation = baselineVal("dna.operational.location_premises");
  const baselineEmployees = baselineVal("dna.operational.employee_count", true);
  const baselineActivities = baselineVal("dna.operational.business_activities");

  const formatScenarioField = (
    raw: string | null,
    unit: string | null
  ): string | null => {
    if (!raw || raw.trim().length === 0) return null;
    const unitLabel = formatUnitLabel(unit, tCommon);
    return unitLabel ? `${raw.trim()} ${unitLabel}` : raw.trim();
  };

  const comparisonConditions: Array<{
    key: string;
    label: string;
    baselineDisplay: string | null;
    getScenarioDisplay: (s: DigitalTwinScenario) => {
      display: string | null;
      changed: boolean;
    };
  }> = [
    {
      key: "annualTurnover",
      label: tTwin("comparison.rows.annualTurnover"),
      baselineDisplay: baselineTurnover,
      getScenarioDisplay: (s) => {
        const display = formatScenarioField(
          s.proposed_changes.annual_turnover,
          "INR Lakhs"
        );
        return { display, changed: display !== baselineTurnover };
      },
    },
    {
      key: "investment",
      label: tTwin("comparison.rows.investment"),
      baselineDisplay: baselineInvestment,
      getScenarioDisplay: (s) => {
        const display = formatScenarioField(
          s.proposed_changes.investment,
          "INR Lakhs"
        );
        return { display, changed: display !== baselineInvestment };
      },
    },
    {
      key: "productionCapacity",
      label: tTwin("comparison.rows.productionCapacity"),
      baselineDisplay: baselineCapacity,
      getScenarioDisplay: (s) => {
        const display = formatScenarioField(
          s.proposed_changes.production_capacity,
          "Units / month"
        );
        return { display, changed: display !== baselineCapacity };
      },
    },
    {
      key: "locationPremises",
      label: tTwin("comparison.rows.locationPremises"),
      baselineDisplay: baselineLocation,
      getScenarioDisplay: (s) => {
        const baseLoc = formatScenarioField(
          s.proposed_changes.location_premises,
          null
        );
        const suffix =
          s.proposed_changes.additional_locations_count > 0
            ? ` (+${s.proposed_changes.additional_locations_count})`
            : "";
        const display = baseLoc ? `${baseLoc}${suffix}` : null;
        return {
          display,
          changed:
            display !== baselineLocation ||
            s.proposed_changes.premises_mode !== "unchanged",
        };
      },
    },
    {
      key: "employeeCount",
      label: tTwin("comparison.rows.employeeCount"),
      baselineDisplay: baselineEmployees,
      getScenarioDisplay: (s) => {
        const display = formatScenarioField(
          s.proposed_changes.employee_count,
          "Employees"
        );
        return { display, changed: display !== baselineEmployees };
      },
    },
    {
      key: "businessActivities",
      label: tTwin("comparison.rows.businessActivities"),
      baselineDisplay: baselineActivities,
      getScenarioDisplay: (s) => {
        const display = formatScenarioField(
          s.proposed_changes.business_activities,
          null
        );
        return { display, changed: display !== baselineActivities };
      },
    },
  ];

  const baselineUnresolvedCount = Object.values(profile.genes).filter(
    (g) =>
      g.verification_status === "conflicting" ||
      g.verification_status === "stale"
  ).length;

  return (
    <section aria-labelledby="comparison-heading" className="space-y-4">
      <div>
        <h2
          id="comparison-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tTwin("comparison.heading")}
        </h2>
        <p className="mt-1 text-sm text-ink-secondary">
          {tTwin("comparison.subtitle")}
        </p>
      </div>

      {scenarios.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 rounded-md border border-edge bg-card px-4 py-3">
          <span className="mr-1 text-xs font-medium text-ink-secondary">
            {tTwin("comparison.selectScenariosLabel")}:
          </span>
          {scenarios.map((scen) => {
            const checked = selectedCompareIds.includes(scen.id);
            const { title } = getScenarioDisplay(scen, tTwin);
            return (
              <label
                key={scen.id}
                className={`inline-flex cursor-pointer items-center gap-2 rounded border px-2.5 py-1 text-xs transition-colors ${
                  checked
                    ? "border-accent bg-accent text-on-accent"
                    : "border-edge bg-canvas text-ink-secondary hover:border-edge-strong hover:text-ink"
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => onToggleCompareId(scen.id)}
                  className="sr-only"
                />
                <span>{title}</span>
              </label>
            );
          })}
        </div>
      )}

      {comparedScenarios.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tTwin("comparison.emptySelection")}
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-edge bg-card">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-edge bg-canvas text-ink-secondary">
                <th className="min-w-[180px] px-4 py-3 font-semibold text-ink">
                  {tTwin("comparison.attributeColumn")}
                </th>
                <th className="min-w-[200px] px-4 py-3 font-semibold text-status-success-ink">
                  {tTwin("comparison.baselineColumn", {
                    version: profile.current_version,
                  })}
                </th>
                {comparedScenarios.map((scen) => {
                  const { title } = getScenarioDisplay(scen, tTwin);
                  return (
                    <th
                      key={scen.id}
                      className="min-w-[220px] px-4 py-3 font-semibold text-ink"
                    >
                      <div>{title}</div>
                      <div className="mt-0.5 text-[11px] font-normal text-ink-muted">
                        {tTwin(`scenarios.statuses.${scen.status}`)} ·{" "}
                        {tTwin("scenarios.baselineRef", {
                          version: scen.baseline_version,
                        })}
                      </div>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-canvas-muted">
              {comparisonConditions.map((row) => (
                <tr key={row.key}>
                  <td className="px-4 py-3 font-medium text-ink-secondary">
                    {row.label}
                  </td>
                  <td className="px-4 py-3 text-ink">
                    {row.baselineDisplay ?? (
                      <span className="italic text-ink-muted">
                        {tTwin("overview.unknownValue")}
                      </span>
                    )}
                  </td>
                  {comparedScenarios.map((scen) => {
                    const { display, changed } = row.getScenarioDisplay(scen);
                    return (
                      <td
                        key={scen.id}
                        className={`px-4 py-3 ${
                          changed
                            ? "bg-status-warning-bg font-medium text-ink"
                            : "text-ink-secondary"
                        }`}
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span>
                            {display ?? (
                              <span className="italic text-ink-muted">
                                {tTwin("overview.unknownValue")}
                              </span>
                            )}
                          </span>
                          {changed && (
                            <span className="rounded border border-status-warning-border bg-card px-1.5 py-0.5 text-[11px] font-medium text-status-warning-ink">
                              {tTwin("comparison.modifiedTag")}
                            </span>
                          )}
                        </div>
                      </td>
                    );
                  })}
                </tr>
              ))}

              <tr>
                <td className="px-4 py-3 font-medium text-ink-secondary">
                  {tTwin("comparison.rows.changedFactsCount")}
                </td>
                <td className="px-4 py-3 text-ink-muted">—</td>
                {comparedScenarios.map((scen) => (
                  <td key={scen.id} className="px-4 py-3 font-medium text-ink">
                    {scen.evaluation
                      ? tTwin("comparison.countValue", {
                          count: scen.evaluation.changed_facts.length,
                        })
                      : tTwin("overview.notEvaluatedYet")}
                  </td>
                ))}
              </tr>

              <tr>
                <td className="px-4 py-3 font-medium text-ink-secondary align-top">
                  {tTwin("comparison.rows.newlyIdentifiedRequirements")}
                </td>
                <td className="px-4 py-3 text-ink-muted align-top">—</td>
                {comparedScenarios.map((scen) => (
                  <td key={scen.id} className="px-4 py-3 align-top text-ink-secondary">
                    {!scen.evaluation ? (
                      tTwin("overview.notEvaluatedYet")
                    ) : scen.evaluation.potential_requirements.length === 0 ? (
                      tTwin("comparison.noneLabel")
                    ) : (
                      <ul className="list-disc space-y-1 pl-4">
                        {scen.evaluation.potential_requirements.map((req) => (
                          <li key={req}>
                            {tTwin(`evaluation.requirements.${req}`)}
                          </li>
                        ))}
                      </ul>
                    )}
                  </td>
                ))}
              </tr>

              <tr>
                <td className="px-4 py-3 font-medium text-ink-secondary align-top">
                  {tTwin("comparison.rows.noLongerApplicable")}
                </td>
                <td className="px-4 py-3 text-ink-muted align-top">—</td>
                {comparedScenarios.map((scen) => (
                  <td key={scen.id} className="px-4 py-3 align-top text-ink-secondary">
                    {!scen.evaluation ? (
                      tTwin("overview.notEvaluatedYet")
                    ) : scen.evaluation.no_longer_applicable_requirements
                        .length === 0 ? (
                      tTwin("comparison.noneLabel")
                    ) : (
                      <ul className="list-disc space-y-1 pl-4">
                        {scen.evaluation.no_longer_applicable_requirements.map(
                          (item) => (
                            <li key={item}>
                              {tTwin(`evaluation.noLongerApplies.${item}`)}
                            </li>
                          )
                        )}
                      </ul>
                    )}
                  </td>
                ))}
              </tr>

              <tr>
                <td className="px-4 py-3 font-medium text-ink-secondary align-top">
                  {tTwin("comparison.rows.additionalEvidence")}
                </td>
                <td className="px-4 py-3 text-ink-muted align-top">—</td>
                {comparedScenarios.map((scen) => (
                  <td key={scen.id} className="px-4 py-3 align-top text-ink-secondary">
                    {!scen.evaluation ? (
                      tTwin("overview.notEvaluatedYet")
                    ) : scen.evaluation.additional_evidence_keys.length === 0 ? (
                      tTwin("comparison.noneLabel")
                    ) : (
                      <ul className="list-disc space-y-1 pl-4">
                        {scen.evaluation.additional_evidence_keys.map((ev) => (
                          <li key={ev}>{tTwin(`evaluation.evidence.${ev}`)}</li>
                        ))}
                      </ul>
                    )}
                  </td>
                ))}
              </tr>

              <tr>
                <td className="px-4 py-3 font-medium text-ink-secondary">
                  {tTwin("comparison.rows.unresolvedConditions")}
                </td>
                <td className="px-4 py-3 text-status-warning-ink">
                  {tTwin("comparison.countValue", {
                    count:
                      baselineUnresolvedCount +
                      (profile.extracted_candidates.length > 0 ? 1 : 0),
                  })}
                </td>
                {comparedScenarios.map((scen) => (
                  <td key={scen.id} className="px-4 py-3 text-status-warning-ink">
                    {!scen.evaluation
                      ? tTwin("overview.notEvaluatedYet")
                      : tTwin("comparison.countValue", {
                          count:
                            scen.evaluation.unresolved_condition_keys.length,
                        })}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      )}

      {profile && (
        <p className="text-[11px] text-ink-muted">
          {tBusiness("overview.dnaVersion")}: v{profile.current_version}
        </p>
      )}
    </section>
  );
}
