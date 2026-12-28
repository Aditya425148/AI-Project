import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { Profile } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "Profile & Settings",
  description:
    "Manage your personal profile, associated businesses, language preferences, notifications, privacy consent, and security settings.",
};

export default function Page() {
  return (
    <AppShell activeNavId="profile">
      <Profile />
    </AppShell>
  );
}
