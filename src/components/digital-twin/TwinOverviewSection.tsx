"use client";

import { useTranslations } from "next-intl";
import type { DigitalTwinScenario } from "@/config/digitalTwin";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";

function formatTimestamp(iso: string | null): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${date.toISOString().slice(0, 10)} ${date.toISOString().slice(11, 16)} UTC`;
}

interface TwinOverviewSectionProps {
  profile: BusinessProfileRecord;
  scenarios: DigitalTwinScenario[];
  onCreateNewScenario: () => void;
}

export function TwinOverviewSection({
  profile,
  scenarios,
  onCreateNewScenario,
}: TwinOverviewSectionProps) {
  const tTwin = useTranslations("digitalTwin");
  const tBusiness = useTranslations("myBusiness");

  const latestEvaluationIso =
    scenarios
      .map((s) => s.evaluation?.evaluated_at ?? null)
      .filter((v): v is string => v !== null)
      .sort((a, b) => b.localeCompare(a))[0] ?? null;

  const businessName =
    profile.genes["dna.identity.business_name"]?.value ??
    tTwin("overview.unknownValue");

  const getGeneLabel = (geneId: string) => {
    const gene = profile.genes[geneId];
    if (!gene || !gene.value) return null;
    return `${gene.value}${gene.unit ? ` ${gene.unit}` : ""}`;
  };

  const baselineConditions = [
    {
      label: tBusiness("dna.geneFields.annualTurnover"),
      value: getGeneLabel("dna.financial.annual_turnover"),
    },
    {
      label: tBusiness("dna.geneFields.investment"),
      value: getGeneLabel("dna.financial.investment"),
    },
    {
      label: tBusiness("dna.geneFields.locationPremises"),
      value: getGeneLabel("dna.operational.location_premises"),
    },
    {
      label: tBusiness("dna.geneFields.employeeCount"),
      value: getGeneLabel("dna.operational.employee_count"),
    },
    {
      label: tBusiness("dna.geneFields.productionCapacity"),
      value: getGeneLabel("dna.operational.production_capacity"),
    },
    {
      label: tBusiness("overview.operatingStatus"),
      value: tBusiness(`operatingStatuses.${profile.operating_status}`),
    },
  ];

  return (
    <section aria-labelledby="twin-overview-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2
          id="twin-overview-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tTwin("overview.heading")}
        </h2>
        <button
          type="button"
          onClick={onCreateNewScenario}
          className="rounded-md bg-btn-solid px-3.5 py-1.5 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
        >
          + {tTwin("overview.newScenarioButton")}
        </button>
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-6">
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-ink-muted">
              {tTwin("overview.businessLabel")}
            </p>
            <p className="mt-1 text-sm font-semibold text-ink">
              {businessName}
            </p>
            <span className="mt-1.5 inline-block rounded border border-status-success-border bg-status-success-bg px-2 py-0.5 text-[11px] font-medium text-status-success-ink">
              {tTwin("overview.baselineBadge")}
            </span>
          </div>

          <div>
            <p className="text-xs font-medium text-ink-muted">
              {tTwin("overview.dnaVersionLabel")}
            </p>
            <p className="mt-1 font-mono text-sm font-semibold text-ink">
              v{profile.current_version}
            </p>
          </div>

          <div>
            <p className="text-xs font-medium text-ink-muted">
              {tTwin("overview.lastEvaluationLabel")}
            </p>
            <p className="mt-1 font-mono text-xs text-ink">
              {formatTimestamp(latestEvaluationIso) ??
                tTwin("overview.notEvaluatedYet")}
            </p>
          </div>

          <div>
            <p className="text-xs font-medium text-ink-muted">
              {tTwin("overview.savedScenariosLabel")}
            </p>
            <p className="mt-1 text-sm font-semibold text-ink">
              {scenarios.length}
            </p>
          </div>
        </div>

        <div className="border-t border-canvas-muted pt-5">
          <h3 className="mb-3 text-xs font-medium text-ink-muted">
            {tTwin("overview.conditionsHeading")}
          </h3>
          <dl className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2 lg:grid-cols-3">
            {baselineConditions.map((item) => (
              <div key={item.label}>
                <dt className="font-medium text-ink-muted">{item.label}</dt>
                <dd
                  className={`mt-1 ${
                    item.value
                      ? "font-medium text-ink"
                      : "italic text-ink-muted"
                  }`}
                >
                  {item.value ?? tTwin("overview.unknownValue")}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}
