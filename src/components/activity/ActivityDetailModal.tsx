"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import type {
  ActivityExecutionStatus,
  ActivityLogRecord,
} from "@/config/activityLogs";

export const ACTIVITY_STATUS_STYLES: Record<ActivityExecutionStatus, string> = {
  completed: "border-status-success-border bg-status-success-bg text-status-success-ink",
  failed: "border-status-danger-border bg-status-danger-bg text-status-danger-ink",
  requires_review: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
  running: "border-status-info-border bg-status-info-bg text-status-info-ink",
  queued: "border-edge bg-canvas text-ink-secondary",
};

export function formatUtcTimestamp(iso: string | null): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${date.toISOString().slice(0, 10)} ${date.toISOString().slice(11, 16)} UTC`;
}

interface ActivityDetailModalProps {
  activity: ActivityLogRecord | null;
  onClose: () => void;
}

export function ActivityDetailModal({
  activity,
  onClose,
}: ActivityDetailModalProps) {
  const tActivity = useTranslations("activity");
  const tCommon = useTranslations("common");

  useEffect(() => {
    if (!activity) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [activity, onClose]);

  if (!activity) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="activity-detail-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-backdrop p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-edge pb-4">
          <div>
            <p className="font-mono text-xs text-ink-muted">{activity.id}</p>
            <h2
              id="activity-detail-title"
              className="mt-1 text-base font-semibold text-ink"
            >
              {tActivity(`events.${activity.event_type}.title`)}
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-ink-secondary">
              {tActivity(`events.${activity.event_type}.description`)}
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="shrink-0 rounded border border-edge px-2.5 py-1 text-xs font-medium text-ink-secondary hover:border-edge-strong hover:text-ink"
          >
            {tCommon("actions.close")}
          </button>
        </div>

        <dl className="mt-4 grid grid-cols-1 gap-4 text-xs sm:grid-cols-2">
          <div>
            <dt className="font-medium text-ink-muted">
              {tActivity("detailModal.category")}
            </dt>
            <dd className="mt-1 text-ink">
              {tActivity(`categories.${activity.category}`)}
            </dd>
          </div>

          <div>
            <dt className="font-medium text-ink-muted">
              {tActivity("detailModal.status")}
            </dt>
            <dd className="mt-1">
              <span
                className={`inline-block rounded border px-2 py-0.5 text-[11px] font-medium ${ACTIVITY_STATUS_STYLES[activity.status]}`}
              >
                {tActivity(`statuses.${activity.status}`)}
              </span>
            </dd>
          </div>

          <div>
            <dt className="font-medium text-ink-muted">
              {tActivity("detailModal.timestamp")}
            </dt>
            <dd className="mt-1 font-mono text-ink">
              {formatUtcTimestamp(activity.timestamp)}
            </dd>
          </div>

          <div>
            <dt className="font-medium text-ink-muted">
              {tActivity("detailModal.actor")}
            </dt>
            <dd className="mt-1 text-ink">
              {tActivity(`actors.${activity.actor_key}`)}
            </dd>
          </div>

          <div>
            <dt className="font-medium text-ink-muted">
              {tActivity("detailModal.business")}
            </dt>
            <dd className="mt-1 text-ink">{activity.business_name}</dd>
          </div>

          <div>
            <dt className="font-medium text-ink-muted">
              {tActivity("detailModal.traceId")}
            </dt>
            <dd className="mt-1 font-mono text-ink">
              {activity.trace_id ?? tActivity("detailModal.noneValue")}
            </dd>
          </div>

          <div className="sm:col-span-2">
            <dt className="font-medium text-ink-muted">
              {tActivity("detailModal.relatedRef")}
            </dt>
            <dd className="mt-1 font-mono text-ink">
              {activity.related_reference ?? tActivity("detailModal.noneValue")}
            </dd>
          </div>
        </dl>

        {activity.related_href && (
          <div className="mt-5 border-t border-edge pt-4 text-right">
            <Link
              href={activity.related_href}
              onClick={onClose}
              className="inline-block rounded-md bg-btn-solid px-4 py-2 text-xs font-medium text-btn-solid-text hover:bg-btn-solid-hover"
            >
              {tActivity("detailModal.openRelatedPage")}
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
