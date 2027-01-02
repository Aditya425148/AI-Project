import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { Twin } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "Regulatory Digital Twin",
  description:
    "Simulate hypothetical financial or operational changes against your confirmed Regulatory DNA baseline without altering live business records.",
};

export default function Page() {
  return (
    <AppShell activeNavId="digital-twin">
      <Twin />
    </AppShell>
  );
}
