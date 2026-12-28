import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { ActivityView } from "@/components/activity/ActivityView";

export const metadata: Metadata = {
  title: "Activity & Audit Logs",
  description:
    "Inspect chronological system events, department agent executions, and immutable Regulatory DNA audit records.",
};

export default function ActivityPage() {
  return (
    <AppShell activeNavId="activity">
      <ActivityView />
    </AppShell>
  );
}
