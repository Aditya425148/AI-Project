"use client";

import { useTranslations } from "next-intl";
import { AGENT_REGISTRY } from "@/config/agents";
import { AgentCard } from "./AgentCard";

export function AgentPreviewSection() {
  const tAgents = useTranslations("agents");

  return (
    <section
      aria-labelledby="agents-section-title"
      className="mx-auto w-full max-w-5xl space-y-6"
    >
      <div className="border-b border-edge pb-4">
        <h1
          id="agents-section-title"
          className="text-2xl font-semibold tracking-tight text-ink"
        >
          {tAgents("sectionTitle")}
        </h1>
        <p className="mt-1 text-sm text-ink-secondary">
          {tAgents("sectionSubtitle")}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {AGENT_REGISTRY.map((agent) => (
          <AgentCard key={agent.id} agent={agent} />
        ))}
      </div>
    </section>
  );
}
