import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { ChatHistoryView } from "@/components/history/ChatHistoryView";

export const metadata: Metadata = {
  title: "Chat History",
  description:
    "Search, pin, rename, archive, restore, or reopen your SAMVAY AI department conversations.",
};

export default function HistoryPage() {
  return (
    <AppShell activeNavId="home">
      <ChatHistoryView />
    </AppShell>
  );
}
