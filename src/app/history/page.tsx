import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { History } from "@/components/WorkspaceViews";
export const metadata: Metadata = {
  title: "Chat History",
  description:
    "Search, pin, rename, archive, restore, or reopen your SAMVAY AI department conversations.",
};

export default function Page() {
  return (
    <AppShell activeNavId="history">
      <History />
    </AppShell>
  );
}
