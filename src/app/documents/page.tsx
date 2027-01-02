import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { Documents } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "Documents & Evidence",
  description:
    "Upload, categorize, inspect extracted evidence, resolve conflicting records, and link supporting documents to Regulatory DNA.",
};

export default function Page() {
  return (
    <AppShell activeNavId="documents">
      <Documents />
    </AppShell>
  );
}
