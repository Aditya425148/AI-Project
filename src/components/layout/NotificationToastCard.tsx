"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import type {
  NotificationCategory,
  SystemNotificationRecord,
} from "@/config/activityLogs";

interface NotificationToastCardProps {
  notification: SystemNotificationRecord;
  relativeTimeLabel: string;
  isInteractive: boolean;
  isDismissing: boolean;
  onOpen: (id: string) => void;
  onMarkRead: (id: string) => void;
  onDismiss: (id: string) => void;
}

function getCategoryPillClass(category: NotificationCategory): string {
  switch (category) {
    case "conflicting_info":
    case "agent_task_failed":
      return "bg-status-danger-bg text-status-danger-ink";
    case "agent_task_completed":
    case "readiness_report_available":
      return "bg-status-success-bg text-status-success-ink";
    case "pending_confirmation":
    case "expiring_evidence":
    case "missing_documents":
      return "bg-status-warning-bg text-status-warning-ink";
    default:
      return "bg-canvas-muted text-ink-secondary";
  }
}

export function formatRelativeNotificationTime(
  isoTimestamp: string,
  nowMs: number | null,
  tActivity: ReturnType<typeof useTranslations>
): string {
  if (nowMs === null) {
    return isoTimestamp.slice(0, 10);
  }

  const createdMs = new Date(isoTimestamp).getTime();
  if (Number.isNaN(createdMs)) {
    return isoTimestamp.slice(0, 10);
  }

  const diffMs = Math.max(0, nowMs - createdMs);
  const diffMins = Math.floor(diffMs / 60000);
  if (diffMins < 1) {
    return tActivity("notifications.time.justNow");
  }
  if (diffMins < 60) {
    return tActivity("notifications.time.minutesAgo", { count: diffMins });
  }
  const diffHours = Math.floor(diffMins / 60);
  if (diffHours < 24) {
    return tActivity("notifications.time.hoursAgo", { count: diffHours });
  }
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays === 1) {
    return tActivity("notifications.time.yesterday");
  }
  return tActivity("notifications.time.daysAgo", { count: diffDays });
}

export function NotificationToastCard({
  notification,
  relativeTimeLabel,
  isInteractive,
  isDismissing,
  onOpen,
  onMarkRead,
  onDismiss,
}: NotificationToastCardProps) {
  const tActivity = useTranslations("activity");
  const isUnread = !notification.read;

  return (
    <div
      className={`rounded-2xl border bg-card p-4 shadow-[var(--shadow-popover)] transition-all duration-200 ${
        isUnread ? "border-edge-strong/80" : "border-edge"
      } ${
        isInteractive
          ? "hover:border-edge-strong"
          : "pointer-events-none select-none"
      } ${isDismissing ? "translate-x-4 scale-[0.96] opacity-0" : ""}`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          {isUnread && (
            <span
              aria-hidden="true"
              className="h-2 w-2 shrink-0 rounded-full bg-accent"
            />
          )}
          <span
            className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[12px] font-medium leading-snug ${getCategoryPillClass(
              notification.category
            )}`}
          >
            {tActivity(`notifications.types.${notification.category}`)}
          </span>
        </div>

        <span className="shrink-0 text-[12px] text-ink-muted">
          {relativeTimeLabel}
        </span>
      </div>

      <h3
        className={`mt-2.5 text-[16px] leading-snug ${
          isUnread ? "font-semibold text-ink" : "font-medium text-ink-secondary"
        }`}
      >
        {tActivity(`notifications.items.${notification.translation_key}.title`)}
      </h3>

      <p className="mt-1.5 text-[14px] leading-relaxed text-ink-secondary">
        {tActivity(
          `notifications.items.${notification.translation_key}.description`
        )}
      </p>

      <div
        className="mt-3.5 flex flex-wrap items-center justify-between gap-3"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex flex-wrap items-center gap-3.5">
          <Link
            href={notification.target_href}
            tabIndex={isInteractive ? undefined : -1}
            onClick={() => onOpen(notification.id)}
            className="inline-flex items-center rounded-lg bg-accent-soft px-3 py-1 text-[13px] font-medium text-accent-ink transition-colors hover:bg-accent hover:text-on-accent"
          >
            {tActivity("notifications.openPage")}
          </Link>

          {isUnread && (
            <button
              type="button"
              tabIndex={isInteractive ? undefined : -1}
              onClick={() => onMarkRead(notification.id)}
              className="text-[13px] font-medium text-ink-secondary transition-colors hover:text-ink"
            >
              {tActivity("notifications.markRead")}
            </button>
          )}
        </div>

        <button
          type="button"
          tabIndex={isInteractive ? undefined : -1}
          onClick={() => onDismiss(notification.id)}
          className="text-[13px] text-ink-muted transition-colors hover:text-ink"
        >
          {tActivity("notifications.dismiss")}
        </button>
      </div>
    </div>
  );
}
