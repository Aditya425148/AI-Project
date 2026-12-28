import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { AgentPreviewSection } from "@/components/agents/AgentPreviewSection";

export const metadata: Metadata = {
  title: "Department Agents",
  description:
    "Explore AI department assistants for GST, MSME, Food Safety, Municipal, Labour, and Environment mediation.",
};

export default function AgentsIndexPage() {
  return (
    <AppShell activeNavId="agents">
      <AgentPreviewSection />
    </AppShell>
  );
}
