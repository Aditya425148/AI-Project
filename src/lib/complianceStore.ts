"use client";

import { useSyncExternalStore } from "react";
import {
  INITIAL_ACTION_PLAN_TASKS,
  INITIAL_MOCK_DRAFTS,
  type ActionPlanTaskRecord,
  type ActionTaskStatus,
  type AuditCheckRecord,
  type MockApplicationDraft,
} from "@/config/complianceReadiness";
import type {
  DocumentConflictRecord,
  EvidenceDocumentRecord,
} from "@/config/documents";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";

export interface ComplianceStoreState {
  tasks: ActionPlanTaskRecord[];
  drafts: MockApplicationDraft[];
}

const COMPLIANCE_STORAGE_KEY = "samvay.complianceReadiness.v1";
const COMPLIANCE_CHANGE_EVENT = "samvay-compliance-readiness-change";

const DEFAULT_COMPLIANCE_STATE: ComplianceStoreState = {
  tasks: INITIAL_ACTION_PLAN_TASKS.map((t) => t),
  drafts: INITIAL_MOCK_DRAFTS.map((d) => d),
};

let cachedRaw: string | null = null;
let cachedState: ComplianceStoreState = DEFAULT_COMPLIANCE_STATE;

function isValidState(value: unknown): value is ComplianceStoreState {
  if (!value || typeof value !== "object") return false;
  const c = value as Partial<ComplianceStoreState>;
  return Array.isArray(c.tasks) && Array.isArray(c.drafts);
}

function readStateFromStorage(): ComplianceStoreState {
  if (typeof window === "undefined") {
    return DEFAULT_COMPLIANCE_STATE;
  }

  const raw = window.localStorage.getItem(COMPLIANCE_STORAGE_KEY);
  if (raw === null) {
    cachedRaw = null;
    cachedState = DEFAULT_COMPLIANCE_STATE;
    return cachedState;
  }

  if (raw === cachedRaw) {
    return cachedState;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (isValidState(parsed)) {
      cachedRaw = raw;
      cachedState = parsed;
      return cachedState;
    }
  } catch {
    // Fall back to default seeded state
  }

  cachedRaw = null;
  cachedState = DEFAULT_COMPLIANCE_STATE;
  return cachedState;
}

function writeStateToStorage(nextState: ComplianceStoreState): void {
  const serialized = JSON.stringify(nextState);
  cachedRaw = serialized;
  cachedState = nextState;
  window.localStorage.setItem(COMPLIANCE_STORAGE_KEY, serialized);
  window.dispatchEvent(new Event(COMPLIANCE_CHANGE_EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(COMPLIANCE_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(COMPLIANCE_CHANGE_EVENT, callback);
  };
}

function getServerSnapshot(): ComplianceStoreState {
  return DEFAULT_COMPLIANCE_STATE;
}

export function useComplianceStore(): ComplianceStoreState {
  return useSyncExternalStore(
    subscribe,
    readStateFromStorage,
    getServerSnapshot
  );
}

export function updateActionTaskStatus(
  taskId: string,
  status: ActionTaskStatus
): void {
  const current = readStateFromStorage();
  writeStateToStorage({
    ...current,
    tasks: current.tasks.map((task) =>
      task.id === taskId ? { ...task, status } : task
    ),
  });
}

export function updateMockApplicationDraft(
  draftId: string,
  updatedValues: Record<string, string>
): void {
  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();

  writeStateToStorage({
    ...current,
    drafts: current.drafts.map((draft) => {
      if (draft.id !== draftId) return draft;
      return {
        ...draft,
        updated_at: nowIso,
        fields: draft.fields.map((field) => {
          const nextVal = updatedValues[field.field_key]?.trim() ?? "";
          return {
            ...field,
            value: nextVal.length > 0 ? nextVal : null,
            source_reference:
              nextVal.length > 0
                ? field.source_reference ?? "Draft Edit"
                : null,
          };
        }),
      };
    }),
  });
}

export function computeLiveAuditChecks(
  profile: BusinessProfileRecord | null,
  documents: EvidenceDocumentRecord[],
  conflicts: DocumentConflictRecord[],
  tasks: ActionPlanTaskRecord[]
): AuditCheckRecord[] {
  const genes = profile ? Object.values(profile.genes) : [];
  const hasIncompleteGenes = genes.some((g) => g.value === null);
  const hasStaleGenes = genes.some((g) => g.verification_status === "stale");
  const hasConflictingGenes = genes.some(
    (g) => g.verification_status === "conflicting"
  );
  const hasUserOnlyGenes = genes.some(
    (g) => g.verification_status === "user_reported"
  );
  const hasExpiredOrIncompleteDocs = documents.some(
    (d) =>
      d.verification_status === "expired" ||
      d.verification_status === "incomplete"
  );
  const hasOpenConflicts = conflicts.some((c) => c.status !== "resolved");
  const hasBlockedTasks = tasks.some((t) => t.status === "blocked");

  return [
    {
      id: "AUD-01",
      check_type: "required_fields",
      result: hasIncompleteGenes ? "requires_review" : "passed",
      related_evidence: "Regulatory DNA (Investment, Capacity, Rule Refs)",
      related_requirement_id: "REQ-03",
      critical: false,
    },
    {
      id: "AUD-02",
      check_type: "evidence_availability",
      result: hasExpiredOrIncompleteDocs ? "requires_review" : "passed",
      related_evidence: "Q1-Employee-Muster-Roll.pdf, Audited-ITR-Summary-FY25.pdf",
      related_requirement_id: "REQ-04",
      critical: false,
    },
    {
      id: "AUD-03",
      check_type: "business_consistency",
      result: hasConflictingGenes || hasOpenConflicts ? "failed" : "passed",
      related_evidence: "MIDC-Premises-Lease-2024.pdf vs Municipal-Trade-License-Scan.jpg",
      related_requirement_id: "REQ-01",
      critical: true,
    },
    {
      id: "AUD-04",
      check_type: "regulatory_prerequisites",
      result: hasBlockedTasks ? "blocked" : "passed",
      related_evidence: "TSK-01 → TSK-03 / TSK-06",
      related_requirement_id: "REQ-01",
      critical: true,
    },
    {
      id: "AUD-05",
      check_type: "source_version_validity",
      result: hasStaleGenes ? "requires_review" : "passed",
      related_evidence: "Q1-Employee-Muster-Roll.pdf",
      related_requirement_id: "REQ-04",
      critical: false,
    },
    {
      id: "AUD-06",
      check_type: "unsupported_claims",
      result: hasUserOnlyGenes ? "requires_review" : "passed",
      related_evidence: "User Onboarding Entries",
      related_requirement_id: "REQ-02",
      critical: false,
    },
    {
      id: "AUD-07",
      check_type: "unresolved_conflicts",
      result: hasOpenConflicts ? "blocked" : "passed",
      related_evidence: "Shop 21 vs Shop 12; Turnover 42.5L vs 48.2L",
      related_requirement_id: "REQ-01",
      critical: true,
    },
  ];
}
