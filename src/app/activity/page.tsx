import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { Agents } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "Activity & Audit Logs",
  description:
    "Inspect chronological system events, department agent executions, and immutable Regulatory DNA audit records.",
};

export default function Page() {
  return (
    <AppShell activeNavId="activity">
      <Agents activity />
    </AppShell>
  );
}
