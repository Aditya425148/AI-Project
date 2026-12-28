import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { Agents } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "Department Agents",
  description:
    "Explore AI department assistants for GST, MSME, Food Safety, Municipal, Labour, and Environment mediation.",
};

export default function Page() {
  return (
    <AppShell activeNavId="agents">
      <Agents />
    </AppShell>
  );
}
