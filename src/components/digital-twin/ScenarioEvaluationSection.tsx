"use client";

import { useTranslations } from "next-intl";
import type { DigitalTwinScenario } from "@/config/digitalTwin";

interface ScenarioEvaluationSectionProps {
  scenario: DigitalTwinScenario | null;
}

export function ScenarioEvaluationSection({
  scenario,
}: ScenarioEvaluationSectionProps) {
  const tTwin = useTranslations("digitalTwin");
  const tBusiness = useTranslations("myBusiness");
  const tAgents = useTranslations("agents");

  const evaluation = scenario?.evaluation ?? null;

  const pipelineStages = [
    { id: "01", label: tTwin("evaluation.pipeline.baseline"), active: true },
    {
      id: "02",
      label: tTwin("evaluation.pipeline.proposed"),
      active: Boolean(scenario),
    },
    {
      id: "03",
      label: tTwin("evaluation.pipeline.evaluation"),
      active: Boolean(evaluation),
    },
    {
      id: "04",
      label: tTwin("evaluation.pipeline.results"),
      active: Boolean(evaluation),
    },
  ];

  function formatUnresolvedCondition(rawKey: string): string {
    if (rawKey === "pending_extracted_reviews") {
      return tTwin("evaluation.unresolved.pendingExtracted");
    }
    if (rawKey.startsWith("conflict:")) {
      const fieldKey = rawKey.slice("conflict:".length);
      return tTwin("evaluation.unresolved.conflict", {
        field: tBusiness(`dna.geneFields.${fieldKey}`),
      });
    }
    if (rawKey.startsWith("stale:")) {
      const fieldKey = rawKey.slice("stale:".length);
      return tTwin("evaluation.unresolved.stale", {
        field: tBusiness(`dna.geneFields.${fieldKey}`),
      });
    }
    return rawKey;
  }

  return (
    <section aria-labelledby="evaluation-heading" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2
          id="evaluation-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tTwin("evaluation.heading")}
        </h2>
        {evaluation && (
          <span className="rounded border border-status-warning-border bg-status-warning-bg px-2.5 py-0.5 text-[11px] font-medium text-status-warning-ink">
            {tTwin("evaluation.simulatedBadge")}
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {pipelineStages.map((stage) => (
          <div
            key={stage.id}
            className={`rounded-md border px-3.5 py-2.5 text-xs ${
              stage.active
                ? "border-edge-active bg-card text-ink"
                : "border-edge bg-canvas text-ink-muted"
            }`}
          >
            <span className="font-mono text-[11px] text-ink-muted">
              {stage.id}
            </span>
            <p className="mt-0.5 font-medium">{stage.label}</p>
          </div>
        ))}
      </div>

      <p className="rounded-md border border-edge bg-canvas-muted px-4 py-2.5 text-xs text-ink-secondary">
        {tTwin("evaluation.disclaimer")}
      </p>

      {!evaluation ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tTwin("evaluation.emptyState")}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 md:col-span-2">
            <h3 className="text-xs font-semibold text-ink">
              {tTwin("evaluation.cards.changedFacts")}
            </h3>
            {evaluation.changed_facts.length === 0 ? (
              <p className="mt-2.5 text-xs text-ink-muted">
                {tTwin("evaluation.noneChanged")}
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-canvas-muted text-xs">
                {evaluation.changed_facts.map((fact) => (
                  <li
                    key={fact.gene_id}
                    className="flex flex-col gap-1 py-2.5 first:pt-1 last:pb-1 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <span className="font-medium text-ink">
                      {tBusiness(`dna.geneFields.${fact.field_key}`)}
                    </span>
                    <span className="text-ink-secondary">
                      <span>
                        {fact.baseline_value
                          ? `${fact.baseline_value}${fact.unit ? ` ${fact.unit}` : ""}`
                          : tTwin("overview.unknownValue")}
                      </span>
                      <span className="mx-2 text-ink-muted">→</span>
                      <span className="font-medium text-ink">
                        {fact.proposed_value
                          ? `${fact.proposed_value}${fact.unit ? ` ${fact.unit}` : ""}`
                          : tTwin("overview.unknownValue")}
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tTwin("evaluation.cards.affectedDepartments")}
            </h3>
            {evaluation.affected_departments.length === 0 ? (
              <p className="mt-2.5 text-xs text-ink-muted">
                {tTwin("evaluation.noneAffected")}
              </p>
            ) : (
              <div className="mt-3 flex flex-wrap gap-2">
                {evaluation.affected_departments.map((deptKey) => (
                  <span
                    key={deptKey}
                    className="rounded border border-edge bg-canvas px-2.5 py-1 text-xs font-medium text-ink"
                  >
                    {tAgents(`items.${deptKey}.name`)}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tTwin("evaluation.cards.missingInformation")}
            </h3>
            {evaluation.missing_information_keys.length === 0 ? (
              <p className="mt-2.5 text-xs text-ink-muted">
                {tTwin("evaluation.noneMissing")}
              </p>
            ) : (
              <ul className="mt-3 list-disc space-y-1.5 pl-4 text-xs text-ink-secondary">
                {evaluation.missing_information_keys.map((fieldKey) => (
                  <li key={fieldKey}>{tBusiness(`dna.geneFields.${fieldKey}`)}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tTwin("evaluation.cards.affectedRequirements")}
            </h3>
            {evaluation.potential_requirements.length === 0 ? (
              <p className="mt-2.5 text-xs text-ink-muted">
                {tTwin("evaluation.noneAffected")}
              </p>
            ) : (
              <ul className="mt-3 list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-ink-secondary">
                {evaluation.potential_requirements.map((reqKey) => (
                  <li key={reqKey}>{tTwin(`evaluation.requirements.${reqKey}`)}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tTwin("evaluation.cards.additionalEvidence")}
            </h3>
            {evaluation.additional_evidence_keys.length === 0 ? (
              <p className="mt-2.5 text-xs text-ink-muted">
                {tTwin("evaluation.noneEvidence")}
              </p>
            ) : (
              <ul className="mt-3 list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-ink-secondary">
                {evaluation.additional_evidence_keys.map((evKey) => (
                  <li key={evKey}>{tTwin(`evaluation.evidence.${evKey}`)}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tTwin("evaluation.cards.reusableDocuments")}
            </h3>
            {evaluation.reusable_documents.length === 0 ? (
              <p className="mt-2.5 text-xs text-ink-muted">
                {tTwin("evaluation.noneReusable")}
              </p>
            ) : (
              <ul className="mt-3 list-disc space-y-1.5 pl-4 font-mono text-xs text-ink-secondary">
                {evaluation.reusable_documents.map((doc) => (
                  <li key={doc}>{doc}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5">
            <h3 className="text-xs font-semibold text-ink">
              {tTwin("evaluation.cards.unresolvedConditions")}
            </h3>
            {evaluation.unresolved_condition_keys.length === 0 ? (
              <p className="mt-2.5 text-xs text-ink-muted">
                {tTwin("evaluation.noneUnresolved")}
              </p>
            ) : (
              <ul className="mt-3 list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-status-warning-ink">
                {evaluation.unresolved_condition_keys.map((rawKey) => (
                  <li key={rawKey}>{formatUnresolvedCondition(rawKey)}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
