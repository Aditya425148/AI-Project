"use client";

import { useMemo } from "react";
import { useTranslations } from "next-intl";
import {
  ACTION_TASK_STATUSES,
  type ActionPlanTaskRecord,
  type ActionTaskPriority,
  type ActionTaskStatus,
} from "@/config/complianceReadiness";
import { updateActionTaskStatus } from "@/lib/complianceStore";

const TASK_STATUS_STYLES: Record<ActionTaskStatus, string> = {
  not_started: "border-edge bg-canvas text-ink-secondary",
  in_progress: "border-status-info-border bg-status-info-bg text-status-info-ink",
  completed: "border-status-success-border bg-status-success-bg text-status-success-ink",
  blocked: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  requires_review: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
};

const PRIORITY_STYLES: Record<ActionTaskPriority, string> = {
  high: "text-status-danger-ink",
  medium: "text-status-warning-ink",
  low: "text-ink-secondary",
};

interface UnifiedActionPlanSectionProps {
  tasks: ActionPlanTaskRecord[];
}

export function UnifiedActionPlanSection({
  tasks,
}: UnifiedActionPlanSectionProps) {
  const tComp = useTranslations("compliance");
  const tAgents = useTranslations("agents");

  const orderedTasks = useMemo(
    () => [...tasks].sort((a, b) => a.sequence_order - b.sequence_order),
    [tasks]
  );

  const taskMap = useMemo(() => {
    const map = new Map<string, ActionPlanTaskRecord>();
    for (const t of tasks) map.set(t.id, t);
    return map;
  }, [tasks]);

  return (
    <section
      id="section-action-plan"
      aria-labelledby="action-plan-heading"
      className="space-y-4"
    >
      <div>
        <h2
          id="action-plan-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tComp("actionPlan.heading")}
        </h2>
        <p className="mt-1 text-xs text-ink-secondary">
          {tComp("actionPlan.subtitle")}
        </p>
      </div>

      {orderedTasks.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-8 text-center text-xs text-ink-muted">
          {tComp("requirements.empty")}
        </div>
      ) : (
        <div className="space-y-3">
          {orderedTasks.map((task) => {
          const prereqNames = task.prerequisite_task_ids
            .map((pid) => {
              const p = taskMap.get(pid);
              return p
                ? `${p.id}: ${tComp(`actionPlan.tasks.${p.translation_key}.name`)}`
                : pid;
            });

          return (
            <article
              key={task.id}
              className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 space-y-4"
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded border border-edge bg-canvas px-2 py-0.5 font-mono text-[11px] font-medium text-ink-secondary">
                      {tComp("actionPlan.sequenceLabel", {
                        order: task.sequence_order,
                      })}{" "}
                      · {task.id}
                    </span>
                    <span className="rounded border border-edge bg-card px-2 py-0.5 text-[11px] text-ink-secondary">
                      {tAgents(`items.${task.department}.name`)}
                    </span>
                    <span
                      className={`text-[11px] font-semibold ${PRIORITY_STYLES[task.priority]}`}
                    >
                      {tComp("actionPlan.priorityLabel")}:{" "}
                      {tComp(`actionPlan.priorities.${task.priority}`)}
                    </span>
                  </div>

                  <h3 className="text-sm font-semibold text-ink">
                    {tComp(`actionPlan.tasks.${task.translation_key}.name`)}
                  </h3>
                  <p className="text-xs leading-relaxed text-ink-secondary">
                    {tComp(
                      `actionPlan.tasks.${task.translation_key}.description`
                    )}
                  </p>
                </div>

                <div className="flex shrink-0 flex-col items-start gap-1.5 sm:items-end">
                  <span
                    className={`rounded border px-2 py-0.5 text-[11px] font-medium ${TASK_STATUS_STYLES[task.status]}`}
                  >
                    {tComp(`actionPlan.statuses.${task.status}`)}
                  </span>
                  <select
                    aria-label={tComp(
                      `actionPlan.tasks.${task.translation_key}.name`
                    )}
                    value={task.status}
                    onChange={(e) =>
                      updateActionTaskStatus(
                        task.id,
                        e.target.value as ActionTaskStatus
                      )
                    }
                    className="rounded border border-edge bg-canvas px-2 py-1 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
                  >
                    {ACTION_TASK_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {tComp(`actionPlan.statuses.${st}`)}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <dl className="grid grid-cols-1 gap-3 border-t border-canvas-muted pt-3.5 text-xs sm:grid-cols-3">
                <div>
                  <dt className="font-medium text-ink-muted">
                    {tComp("actionPlan.prerequisitesLabel")}
                  </dt>
                  <dd className="mt-1 text-ink-secondary">
                    {prereqNames.length === 0
                      ? tComp("actionPlan.noPrerequisites")
                      : prereqNames.join("; ")}
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-ink-muted">
                    {tComp("actionPlan.requiredDocsLabel")}
                  </dt>
                  <dd className="mt-1 font-mono text-[11px] text-ink-secondary">
                    {task.required_document_names.join(", ")}
                  </dd>
                </div>
                <div>
                  <dt className="font-medium text-ink-muted">
                    {tComp("actionPlan.requirementRefLabel")}
                  </dt>
                  <dd className="mt-1 font-mono text-ink">
                    {task.related_requirement_id}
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
