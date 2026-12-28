import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { MyBusinessView } from "@/components/business/MyBusinessView";

export const metadata: Metadata = {
  title: "My Business",
  description:
    "Manage your business profile, Regulatory DNA facts, version history, and information-sharing consent.",
};

export default function MyBusinessPage() {
  return (
    <AppShell activeNavId="my-business">
      <MyBusinessView />
    </AppShell>
  );
}
