"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import type { AgentAvailability, AgentConfig } from "@/config/agents";

export const AVAILABILITY_BADGE_STYLES: Record<AgentAvailability, string> = {
  ready: "border-status-success-border bg-status-success-bg text-status-success-ink",
  preview: "border-edge bg-canvas text-ink-secondary",
  standby: "border-status-warning-border bg-status-warning-bg text-status-warning-ink",
};

interface AgentCardProps {
  agent: AgentConfig;
}

export function AgentCard({ agent }: AgentCardProps) {
  const tAgents = useTranslations("agents");

  const name = tAgents(`items.${agent.translationKey}.name`);
  const description = tAgents(`items.${agent.translationKey}.shortDescription`);
  const statusLabel = tAgents(`availability.${agent.availability}`);

  return (
    <Link
      href={`/agents/${agent.id}`}
      className="group flex flex-col justify-between rounded-lg border border-edge bg-card shadow-[var(--shadow-card)] p-5 transition-colors hover:border-edge-strong focus:border-edge-active focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/65"
    >
      <div>
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-sm font-semibold text-ink">{name}</h3>
          <span
            className={`shrink-0 rounded border px-2 py-0.5 text-[11px] font-medium ${AVAILABILITY_BADGE_STYLES[agent.availability]}`}
          >
            {statusLabel}
          </span>
        </div>
        <p className="mt-2.5 text-xs leading-relaxed text-ink-secondary">
          {description}
        </p>
      </div>

      <div className="mt-4 border-t border-canvas-muted pt-3">
        <span className="text-xs font-medium text-ink underline-offset-4 group-hover:underline">
          {tAgents("viewDetails")}
        </span>
      </div>
    </Link>
  );
}
