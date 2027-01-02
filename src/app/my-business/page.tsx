import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { Business } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "My Business",
  description:
    "Manage your business profile, Regulatory DNA facts, version history, and information-sharing consent.",
};

export default function Page() {
  return (
    <AppShell activeNavId="my-business">
      <Business />
    </AppShell>
  );
}
