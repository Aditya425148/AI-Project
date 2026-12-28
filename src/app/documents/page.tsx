import type { Metadata } from "next";
import { Suspense } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { DocumentsPageClient } from "@/components/documents/DocumentsPageClient";
import { DocumentsView } from "@/components/documents/DocumentsView";

export const metadata: Metadata = {
  title: "Documents & Evidence",
  description:
    "Upload, categorize, inspect extracted evidence, resolve conflicting records, and link supporting documents to Regulatory DNA.",
};

export default function DocumentsPage() {
  return (
    <Suspense
      fallback={
        <AppShell activeNavId="documents">
          <DocumentsView selectedDocumentId={null} />
        </AppShell>
      }
    >
      <DocumentsPageClient />
    </Suspense>
  );
}
