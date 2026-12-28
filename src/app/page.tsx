import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { PromptWorkspace } from "@/components/home/PromptWorkspace";

export const metadata: Metadata = {
  title: "Home — Your Business. Every Department. One Conversation.",
  description:
    "Start a voice or text conversation with SAMVAY AI about registrations, licences, and compliance for your business.",
};

export default function HomePage() {
  return (
    <AppShell activeNavId="home">
      <PromptWorkspace />
    </AppShell>
  );
}
