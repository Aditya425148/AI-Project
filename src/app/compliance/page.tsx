import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { ComplianceView } from "@/components/compliance/ComplianceView";

export const metadata: Metadata = {
  title: "Compliance & Readiness",
  description:
    "Review unified action plans, requirement tracking, mock application drafts, evidence index, audit checks, and readiness pack previews.",
};

export default function CompliancePage() {
  return (
    <AppShell activeNavId="compliance">
      <ComplianceView />
    </AppShell>
  );
}
