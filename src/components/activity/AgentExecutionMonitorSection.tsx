"use client";

import { useTranslations } from "next-intl";
import type {
  AgentExecutionRecord,
  AgentExecutionState,
} from "@/config/activityLogs";
import { formatUtcTimestamp } from "./ActivityDetailModal";

const EXECUTION_STATE_STYLES: Record<AgentExecutionState, string> = {
  queued: "border-edge bg-canvas text-ink-secondary",
  running: "border-status-info-border bg-status-info-bg text-status-info-ink",
  completed: "border-status-success-border bg-status-success-bg text-status-success-ink",
  failed: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  requires_review: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
};

interface AgentExecutionMonitorSectionProps {
  executions: readonly AgentExecutionRecord[];
}

export function AgentExecutionMonitorSection({
  executions,
}: AgentExecutionMonitorSectionProps) {
  const tActivity = useTranslations("activity");
  const tAgents = useTranslations("agents");

  return (
    <section
      id="section-execution-monitor"
      aria-labelledby="exec-monitor-heading"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="exec-monitor-heading"
            className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
          >
            {tActivity("executionMonitor.heading")}
          </h2>
          <p className="mt-1 text-xs text-ink-secondary">
            {tActivity("executionMonitor.subtitle")}
          </p>
        </div>

        <span className="rounded border border-edge bg-card px-2.5 py-1 font-mono text-[11px] text-ink-secondary">
          {tActivity("executionMonitor.websocketReadyBadge")}
        </span>
      </div>

      <div className="overflow-x-auto rounded-lg border border-edge bg-card">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-edge bg-canvas text-ink-muted">
              <th className="px-4 py-3 font-medium">
                {tActivity("executionMonitor.columns.agent")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("executionMonitor.columns.task")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("executionMonitor.columns.state")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("executionMonitor.columns.timing")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("executionMonitor.columns.requirements")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("executionMonitor.columns.evidence")}
              </th>
              <th className="px-4 py-3 font-medium">
                {tActivity("executionMonitor.columns.outcome")}
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-canvas-muted">
            {executions.length === 0 ? (
              <tr>
                <td
                  colSpan={7}
                  className="px-4 py-8 text-center text-xs text-ink-muted"
                >
                  {tActivity("filters.empty")}
                </td>
              </tr>
            ) : (
              executions.map((exec) => (
                <tr key={exec.task_id}>
                  <td className="px-4 py-3 font-medium text-ink">
                    {tAgents(`items.${exec.agent_key}.name`)}
                  </td>
                  <td className="px-4 py-3">
                    <div className="text-ink">
                      {tActivity(`executionMonitor.tasks.${exec.task_key}`)}
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] text-ink-muted">
                      {exec.task_id}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${EXECUTION_STATE_STYLES[exec.state]}`}
                    >
                      {tActivity(`statuses.${exec.state}`)}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                    <div>
                      {formatUtcTimestamp(exec.started_at) ??
                        tActivity("executionMonitor.notStarted")}
                    </div>
                    <div className="text-ink-muted">
                      {exec.completed_at
                        ? formatUtcTimestamp(exec.completed_at)
                        : exec.state === "running"
                          ? tActivity("executionMonitor.inProgressTime")
                          : "—"}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                    {exec.related_requirement_ids.join(", ")}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-secondary">
                    {exec.evidence_references.length > 0
                      ? exec.evidence_references.join(", ")
                      : tActivity("executionMonitor.noEvidence")}
                  </td>
                  <td className="px-4 py-3 text-ink-secondary">
                    {tActivity(
                      `executionMonitor.outcomes.${exec.validation_outcome}`
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
