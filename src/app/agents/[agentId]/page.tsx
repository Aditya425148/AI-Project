import type { Metadata } from "next";
import { Suspense } from "react";
import { notFound } from "next/navigation";
import { AGENT_REGISTRY, getAgentById } from "@/config/agents";
import { AgentPageClient } from "@/components/agents/AgentPageClient";
import { AppShell } from "@/components/layout/AppShell";
import { AgentDetails } from "@/components/agents/AgentDetails";

export function generateStaticParams() {
  return AGENT_REGISTRY.map((agent) => ({
    agentId: agent.id,
  }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ agentId: string }>;
}): Promise<Metadata> {
  const { agentId } = await params;
  const agent = getAgentById(agentId);
  if (!agent) {
    return { title: "Department Agent" };
  }
  const readableName = agent.id
    .split("-")
    .map((part) =>
      part === "gst" || part === "msme"
        ? part.toUpperCase()
        : part.charAt(0).toUpperCase() + part.slice(1)
    )
    .join(" ");
  return {
    title: readableName,
    description: `Workspace, regulatory capabilities, documents, and recent activity for the ${readableName} department assistant.`,
  };
}

export default async function AgentDetailPage({
  params,
}: {
  params: Promise<{ agentId: string }>;
}) {
  const { agentId } = await params;
  const agent = getAgentById(agentId);

  if (!agent) {
    notFound();
  }

  return (
    <Suspense
      fallback={
        <AppShell activeNavId="agents" activeConversationId={null}>
          <AgentDetails agent={agent} activeConversationId={null} />
        </AppShell>
      }
    >
      <AgentPageClient agent={agent} />
    </Suspense>
  );
}
