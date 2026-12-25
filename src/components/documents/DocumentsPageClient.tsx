"use client";

import { useSearchParams } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { DocumentsView } from "./DocumentsView";

export function DocumentsPageClient() {
  const searchParams = useSearchParams();
  const docId = searchParams.get("doc");

  return (
    <AppShell activeNavId="documents">
      <DocumentsView selectedDocumentId={docId} />
    </AppShell>
  );
}
