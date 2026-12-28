import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { Compliance } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "Compliance & Readiness",
  description:
    "Review unified action plans, requirement tracking, mock application drafts, evidence index, audit checks, and readiness pack previews.",
};

export default function Page() {
  return (
    <AppShell activeNavId="compliance">
      <Compliance />
    </AppShell>
  );
}
