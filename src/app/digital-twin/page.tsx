import type { Metadata } from "next";
import { AppShell } from "@/components/layout/AppShell";
import { DigitalTwinView } from "@/components/digital-twin/DigitalTwinView";

export const metadata: Metadata = {
  title: "Regulatory Digital Twin",
  description:
    "Simulate hypothetical financial or operational changes against your confirmed Regulatory DNA baseline without altering live business records.",
};

export default function DigitalTwinPage() {
  return (
    <AppShell activeNavId="digital-twin">
      <DigitalTwinView />
    </AppShell>
  );
}
