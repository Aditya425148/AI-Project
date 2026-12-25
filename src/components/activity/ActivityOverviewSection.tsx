"use client";

import { useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import {
  ACTIVITY_CATEGORIES,
  ACTIVITY_STATUSES,
  type ActivityCategory,
  type ActivityExecutionStatus,
  type ActivityLogRecord,
} from "@/config/activityLogs";
import { AGENT_REGISTRY, type AgentRegistryKey } from "@/config/agents";
import {
  ACTIVITY_STATUS_STYLES,
  ActivityDetailModal,
  formatUtcTimestamp,
} from "./ActivityDetailModal";

const REFERENCE_ANCHOR_MS = Date.parse("2026-12-25T23:59:59.000Z");

type DatePreset = "all" | "today" | "last7" | "last30";

interface ActivityOverviewSectionProps {
  activities: readonly ActivityLogRecord[];
}

export function ActivityOverviewSection({
  activities,
}: ActivityOverviewSectionProps) {
  const tActivity = useTranslations("activity");
  const tAgents = useTranslations("agents");

  const [searchQuery, setSearchQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<
    ActivityCategory | "all"
  >("all");
  const [departmentFilter, setDepartmentFilter] = useState<
    AgentRegistryKey | "all"
  >("all");
  const [statusFilter, setStatusFilter] = useState<
    ActivityExecutionStatus | "all"
  >("all");
  const [datePreset, setDatePreset] = useState<DatePreset>("all");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [sortOrder, setSortOrder] = useState<"newest" | "oldest">("newest");
  const [selectedActivity, setSelectedActivity] =
    useState<ActivityLogRecord | null>(null);

  const hasActiveFilters =
    searchQuery.trim().length > 0 ||
    categoryFilter !== "all" ||
    departmentFilter !== "all" ||
    statusFilter !== "all" ||
    datePreset !== "all" ||
    fromDate.length > 0 ||
    toDate.length > 0;

  function clearAllFilters() {
    setSearchQuery("");
    setCategoryFilter("all");
    setDepartmentFilter("all");
    setStatusFilter("all");
    setDatePreset("all");
    setFromDate("");
    setToDate("");
  }

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();

    const list = activities.filter((act) => {
      if (categoryFilter !== "all" && act.category !== categoryFilter) {
        return false;
      }
      if (departmentFilter !== "all" && act.department !== departmentFilter) {
        return false;
      }
      if (statusFilter !== "all" && act.status !== statusFilter) {
        return false;
      }

      const tsMs = Date.parse(act.timestamp);
      const dayStr = act.timestamp.slice(0, 10);

      if (datePreset === "today" && dayStr !== "2026-12-25") {
        return false;
      }
      if (
        datePreset === "last7" &&
        REFERENCE_ANCHOR_MS - tsMs > 7 * 86_400_000
      ) {
        return false;
      }
      if (
        datePreset === "last30" &&
        REFERENCE_ANCHOR_MS - tsMs > 30 * 86_400_000
      ) {
        return false;
      }
      if (fromDate && dayStr < fromDate) {
        return false;
      }
      if (toDate && dayStr > toDate) {
        return false;
      }

      if (q) {
        const title = tActivity(
          `events.${act.event_type}.title`
        ).toLowerCase();
        const desc = tActivity(
          `events.${act.event_type}.description`
        ).toLowerCase();
        const matches =
          act.id.toLowerCase().includes(q) ||
          title.includes(q) ||
          desc.includes(q) ||
          (act.trace_id?.toLowerCase().includes(q) ?? false) ||
          (act.related_reference?.toLowerCase().includes(q) ?? false);
        if (!matches) return false;
      }

      return true;
    });

    return [...list].sort((a, b) =>
      sortOrder === "newest"
        ? b.timestamp.localeCompare(a.timestamp)
        : a.timestamp.localeCompare(b.timestamp)
    );
  }, [
    activities,
    searchQuery,
    categoryFilter,
    departmentFilter,
    statusFilter,
    datePreset,
    fromDate,
    toDate,
    sortOrder,
    tActivity,
  ]);

  return (
    <section
      id="section-timeline"
      aria-labelledby="timeline-heading"
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="timeline-heading"
          className="text-xs font-semibold uppercase tracking-wider text-ink-muted"
        >
          {tActivity("timeline.heading")}
        </h2>
        <span className="text-xs text-ink-muted">
          {tActivity("filters.countLabel", { count: filtered.length })}
        </span>
      </div>

      {/* Filters & Search */}
      <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-4 space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={tActivity("filters.searchPlaceholder")}
            aria-label={tActivity("filters.searchPlaceholder")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink placeholder:text-ink-muted focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65 sm:col-span-2"
          />

          <select
            value={categoryFilter}
            onChange={(e) =>
              setCategoryFilter(e.target.value as ActivityCategory | "all")
            }
            aria-label={tActivity("categories.all")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="all">{tActivity("categories.all")}</option>
            {ACTIVITY_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {tActivity(`categories.${cat}`)}
              </option>
            ))}
          </select>

          <select
            value={departmentFilter}
            onChange={(e) =>
              setDepartmentFilter(e.target.value as AgentRegistryKey | "all")
            }
            aria-label={tActivity("filters.allDepartments")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="all">{tActivity("filters.allDepartments")}</option>
            {AGENT_REGISTRY.map((agent) => (
              <option key={agent.id} value={agent.translationKey}>
                {tAgents(`items.${agent.translationKey}.name`)}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <select
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(
                e.target.value as ActivityExecutionStatus | "all"
              )
            }
            aria-label={tActivity("statuses.all")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="all">{tActivity("statuses.all")}</option>
            {ACTIVITY_STATUSES.map((st) => (
              <option key={st} value={st}>
                {tActivity(`statuses.${st}`)}
              </option>
            ))}
          </select>

          <select
            value={datePreset}
            onChange={(e) => setDatePreset(e.target.value as DatePreset)}
            aria-label={tActivity("filters.datePresets.all")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="all">
              {tActivity("filters.datePresets.all")}
            </option>
            <option value="today">
              {tActivity("filters.datePresets.today")}
            </option>
            <option value="last7">
              {tActivity("filters.datePresets.last7")}
            </option>
            <option value="last30">
              {tActivity("filters.datePresets.last30")}
            </option>
          </select>

          <input
            type="date"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
            aria-label={tActivity("filters.fromDateLabel")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          />

          <input
            type="date"
            value={toDate}
            onChange={(e) => setToDate(e.target.value)}
            aria-label={tActivity("filters.toDateLabel")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          />

          <select
            value={sortOrder}
            onChange={(e) =>
              setSortOrder(e.target.value as "newest" | "oldest")
            }
            aria-label={tActivity("filters.sortNewest")}
            className="rounded-md border border-edge bg-card px-3 py-2 text-xs text-ink focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
          >
            <option value="newest">{tActivity("filters.sortNewest")}</option>
            <option value="oldest">{tActivity("filters.sortOldest")}</option>
          </select>
        </div>

        {hasActiveFilters && (
          <div className="flex justify-end">
            <button
              type="button"
              onClick={clearAllFilters}
              className="text-xs font-medium text-ink-secondary underline underline-offset-2 hover:text-ink"
            >
              {tActivity("filters.clearFilters")}
            </button>
          </div>
        )}
      </div>

      {/* Chronological Timeline */}
      {filtered.length === 0 ? (
        <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] px-6 py-10 text-center space-y-3">
          <p className="text-xs text-ink-muted">{tActivity("filters.empty")}</p>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={clearAllFilters}
              className="rounded border border-edge bg-canvas px-3 py-1.5 text-xs font-medium text-ink"
            >
              {tActivity("filters.clearFilters")}
            </button>
          )}
        </div>
      ) : (
        <ol className="space-y-3 border-l border-edge pl-5">
          {filtered.map((act) => (
            <li key={act.id} className="relative">
              <div className="rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-4 transition-colors hover:border-edge-strong">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px] font-medium text-ink-muted">
                        {act.id}
                      </span>
                      <span className="rounded border border-edge bg-canvas px-2 py-0.5 text-[11px] text-ink-secondary">
                        {tActivity(`categories.${act.category}`)}
                      </span>
                      {act.department && (
                        <span className="rounded border border-edge bg-card px-2 py-0.5 text-[11px] text-ink-secondary">
                          {tAgents(`items.${act.department}.name`)}
                        </span>
                      )}
                      <span
                        className={`rounded border px-2 py-0.5 text-[11px] font-medium ${ACTIVITY_STATUS_STYLES[act.status]}`}
                      >
                        {tActivity(`statuses.${act.status}`)}
                      </span>
                    </div>

                    <h3 className="text-sm font-semibold text-ink">
                      {tActivity(`events.${act.event_type}.title`)}
                    </h3>
                    <p className="text-xs leading-relaxed text-ink-secondary">
                      {tActivity(`events.${act.event_type}.description`)}
                    </p>

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-[11px] text-ink-muted">
                      <span className="font-mono">
                        {formatUtcTimestamp(act.timestamp)}
                      </span>
                      <span>{tActivity(`actors.${act.actor_key}`)}</span>
                      {act.related_reference && (
                        <span className="font-mono">{act.related_reference}</span>
                      )}
                      {act.trace_id && (
                        <span className="font-mono">
                          {tActivity("timeline.traceLabel")}: {act.trace_id}
                        </span>
                      )}
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => setSelectedActivity(act)}
                    className="w-fit shrink-0 rounded border border-edge bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-edge-strong hover:bg-canvas-muted"
                  >
                    {tActivity("timeline.viewDetails")}
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}

      <ActivityDetailModal
        activity={selectedActivity}
        onClose={() => setSelectedActivity(null)}
      />
    </section>
  );
}
