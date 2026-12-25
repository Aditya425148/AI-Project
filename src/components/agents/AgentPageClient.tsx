"use client";

import { useSearchParams } from "next/navigation";
import type { AgentConfig } from "@/config/agents";
import { AppShell } from "@/components/layout/AppShell";
import { AgentDetails } from "./AgentDetails";

export function AgentPageClient({ agent }: { agent: AgentConfig }) {
  const searchParams = useSearchParams();
  const conversationId = searchParams.get("conversation");

  return (
    <AppShell activeNavId="agents" activeConversationId={conversationId}>
      <AgentDetails agent={agent} activeConversationId={conversationId} />
    </AppShell>
  );
}
