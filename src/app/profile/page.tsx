import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { ProfileView } from "@/components/profile/ProfileView";

export const metadata: Metadata = {
  title: "Profile & Settings",
  description:
    "Manage your personal profile, associated businesses, language preferences, notifications, privacy consent, and security settings.",
};

export default function ProfilePage() {
  return (
    <AppShell activeNavId="">
      <ProfileView />
    </AppShell>
  );
}
