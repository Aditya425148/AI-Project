"use client";

import { useState } from "react";
import { useTranslations } from "next-intl";
import type {
  ActionPlanTaskRecord,
  AuditCheckRecord,
  MockApplicationDraft,
  RequirementRecord,
} from "@/config/complianceReadiness";
import type { DigitalTwinScenario } from "@/config/digitalTwin";
import type { EvidenceDocumentRecord } from "@/config/documents";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import { getScenarioDisplay } from "@/lib/digitalTwinDisplay";

interface ReadinessPackSectionProps {
  profile: BusinessProfileRecord | null;
  tasks: ActionPlanTaskRecord[];
  drafts: MockApplicationDraft[];
  documents: EvidenceDocumentRecord[];
  requirements: readonly RequirementRecord[];
  auditChecks: AuditCheckRecord[];
  scenarios: DigitalTwinScenario[];
}

export function ReadinessPackSection({
  profile,
  tasks,
  drafts,
  documents,
  requirements,
  auditChecks,
  scenarios,
}: ReadinessPackSectionProps) {
  const tComp = useTranslations("compliance");
  const tTwin = useTranslations("digitalTwin");

  const [includeTwin, setIncludeTwin] = useState(true);
  const [previewOpen, setPreviewOpen] = useState(false);

  function handleDownloadJson() {
    const payload = {
      schema_version: "samvay.readiness_pack.v1",
      generated_at: new Date().toISOString(),
      submission_status: "MOCK_PREVIEW_NOT_SUBMITTED",
      business_profile_id: profile?.id ?? null,
      regulatory_dna_version: profile?.current_version ?? null,
      action_plan: tasks,
      mock_application_drafts: drafts,
      evidence_documents: documents.map((d) => ({
        id: d.id,
        name: d.name,
        category: d.category,
        verification_status: d.verification_status,
        related_gene_ids: d.related_gene_ids,
      })),
      regulatory_rule_trace: requirements.map((r) => ({
        id: r.id,
        department: r.department,
        applicability: r.applicability,
        original_clause: r.original_clause,
      })),
      independent_audit_report: auditChecks,
      digital_twin_scenarios: includeTwin
        ? scenarios.map((s) => ({
            id: s.id,
            baseline_version: s.baseline_version,
            status: s.status,
            evaluation: s.evaluation,
          }))
        : [],
    };

    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = window.document.createElement("a");
    link.href = url;
    link.download = `samvay-readiness-pack-v${profile?.current_version ?? 1}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section
      id="section-readiness-pack"
      aria-labelledby="readiness-pack-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="readiness-pack-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tComp("readinessPack.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">
          {tComp("readinessPack.subtitle")}
        </p>
      </div>

      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6 space-y-5">
        <label className="inline-flex cursor-pointer items-center gap-2.5 text-xs text-ink">
          <input
            type="checkbox"
            checked={includeTwin}
            onChange={(e) => setIncludeTwin(e.target.checked)}
            className="h-3.5 w-3.5 accent-accent"
          />
          <span>
            {tComp("readinessPack.includeTwinToggle", {
              count: scenarios.length,
            })}
          </span>
        </label>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setPreviewOpen((prev) => !prev)}
            className="rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
          >
            {previewOpen
              ? tComp("readinessPack.hidePreviewButton")
              : tComp("readinessPack.previewButton")}
          </button>

          <button
            type="button"
            onClick={handleDownloadJson}
            className="rounded-md border border-edge-strong bg-canvas px-3.5 py-2 text-xs font-medium text-ink hover:bg-canvas-muted"
          >
            {tComp("readinessPack.downloadJsonButton")}
          </button>

          <button
            type="button"
            onClick={() => {
              setPreviewOpen(true);
              window.print();
            }}
            className="rounded-md border border-edge bg-card px-3.5 py-2 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
          >
            {tComp("readinessPack.printPreviewButton")}
          </button>
        </div>

        {previewOpen && (
          <div className="space-y-6 border-t border-edge pt-5">
            <p className="rounded border border-status-warning-border bg-status-warning-bg px-4 py-2.5 text-xs font-medium text-status-warning-ink">
              {tComp("readinessPack.previewDisclaimer")}
            </p>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">
                {tComp("readinessPack.sections.s1")}
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-xs text-ink-secondary">
                {tasks.map((t) => (
                  <li key={t.id}>
                    <span className="font-mono text-[11px]">{t.id}</span> —{" "}
                    {tComp(`actionPlan.tasks.${t.translation_key}.name`)} [
                    {tComp(`actionPlan.statuses.${t.status}`)}]
                  </li>
                ))}
              </ul>
            </div>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">
                {tComp("readinessPack.sections.s2")}
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-xs text-ink-secondary">
                {drafts.map((d) => {
                  const missing = d.fields.filter((f) => !f.value).length;
                  return (
                    <li key={d.id}>
                      {tComp(`drafts.items.${d.translation_key}`)} —{" "}
                      {missing > 0
                        ? tComp("drafts.missingCount", { count: missing })
                        : tComp("drafts.allFieldsPopulated")}
                    </li>
                  );
                })}
              </ul>
            </div>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">
                {tComp("readinessPack.sections.s3")}
              </h3>
              <ul className="list-disc space-y-1 pl-5 font-mono text-[11px] text-ink-secondary">
                {documents.map((doc) => (
                  <li key={doc.id}>
                    {doc.name} ({doc.file_type}) — {doc.verification_status}
                  </li>
                ))}
              </ul>
            </div>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">
                {tComp("readinessPack.sections.s4")}
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-xs text-ink-secondary">
                {requirements.map((r) => (
                  <li key={r.id}>
                    <span className="font-mono text-[11px]">{r.id}</span>:{" "}
                    {r.original_clause}
                  </li>
                ))}
              </ul>
            </div>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">
                {tComp("readinessPack.sections.s5")}
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-xs text-ink-secondary">
                {auditChecks.map((c) => (
                  <li key={c.id}>
                    <span className="font-mono text-[11px]">{c.id}</span> —{" "}
                    {tComp(`audit.checks.${c.check_type}.description`)}: [
                    {tComp(`audit.results.${c.result}`)}]
                  </li>
                ))}
              </ul>
            </div>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">
                {tComp("readinessPack.sections.s6")}
              </h3>
              {!includeTwin || scenarios.length === 0 ? (
                <p className="text-xs text-ink-muted">
                  {tComp("readinessPack.noScenariosIncluded")}
                </p>
              ) : (
                <ul className="list-disc space-y-1 pl-5 text-xs text-ink-secondary">
                  {scenarios.map((scen) => {
                    const { title } = getScenarioDisplay(scen, tTwin);
                    return (
                      <li key={scen.id}>
                        {title} — {tTwin(`scenarios.statuses.${scen.status}`)} (
                        {tTwin("scenarios.baselineRef", {
                          version: scen.baseline_version,
                        })}
                        )
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
