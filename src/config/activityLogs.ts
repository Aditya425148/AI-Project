import type { AgentRegistryKey } from "./agents";

export type ActivityEventType =
  | "business_profile_updated"
  | "regulatory_dna_version_created"
  | "document_uploaded"
  | "document_verified"
  | "document_conflict_detected"
  | "agent_task_initiated"
  | "agent_task_completed"
  | "agent_task_failed"
  | "regulatory_evaluation_performed"
  | "digital_twin_scenario_created"
  | "audit_completed"
  | "readiness_pack_generated";

export type ActivityCategory =
  | "business_dna"
  | "documents_evidence"
  | "agent_execution"
  | "digital_twin"
  | "compliance_audit";

export type ActivityExecutionStatus =
  | "completed"
  | "failed"
  | "requires_review"
  | "running"
  | "queued";

export interface ActivityLogRecord {
  id: string;
  event_type: ActivityEventType;
  category: ActivityCategory;
  department: AgentRegistryKey | null;
  timestamp: string;
  actor_type: "user" | "agent" | "system";
  actor_key: string;
  business_id: string;
  business_name: string;
  related_reference: string | null;
  related_href: string | null;
  status: ActivityExecutionStatus;
  trace_id: string | null;
}

export type AgentExecutionState =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "requires_review";

export type AgentValidationOutcome =
  | "passed"
  | "conflict_detected"
  | "missing_evidence"
  | "adapter_timeout"
  | "pending_execution";

export interface AgentExecutionRecord {
  task_id: string;
  agent_key: AgentRegistryKey;
  task_key: "exe01" | "exe02" | "exe03" | "exe04" | "exe05";
  state: AgentExecutionState;
  started_at: string | null;
  completed_at: string | null;
  related_requirement_ids: string[];
  evidence_references: string[];
  validation_outcome: AgentValidationOutcome;
}

/** Future WebSocket payload contract for live execution updates. */
export interface AgentExecutionStreamEvent {
  event_id: string;
  task_id: string;
  state: AgentExecutionState;
  timestamp: string;
  validation_outcome?: AgentValidationOutcome;
}

export type NotificationCategory =
  | "missing_documents"
  | "conflicting_info"
  | "agent_task_completed"
  | "agent_task_failed"
  | "pending_confirmation"
  | "expiring_evidence"
  | "new_unresolved_requirements"
  | "readiness_report_available";

export interface SystemNotificationRecord {
  id: string;
  category: NotificationCategory;
  translation_key:
    | "n01"
    | "n02"
    | "n03"
    | "n04"
    | "n05"
    | "n06"
    | "n07"
    | "n08";
  created_at: string;
  read: boolean;
  dismissed: boolean;
  target_href: string;
}

export const ACTIVITY_CATEGORIES: readonly ActivityCategory[] = [
  "business_dna",
  "documents_evidence",
  "agent_execution",
  "digital_twin",
  "compliance_audit",
] as const;

export const ACTIVITY_STATUSES: readonly ActivityExecutionStatus[] = [
  "completed",
  "requires_review",
  "running",
  "queued",
  "failed",
] as const;

export const INITIAL_ACTIVITY_LOGS: readonly ActivityLogRecord[] = [
  {
    id: "ACT-2026-012",
    event_type: "readiness_pack_generated",
    category: "compliance_audit",
    department: null,
    timestamp: "2026-12-25T09:40:00.000Z",
    actor_type: "user",
    actor_key: "userOpsLead",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "Readiness Pack Preview (v2)",
    related_href: "/compliance#section-readiness-pack",
    status: "completed",
    trace_id: "TRC-9042-PACK",
  },
  {
    id: "ACT-2026-011",
    event_type: "audit_completed",
    category: "compliance_audit",
    department: "municipal",
    timestamp: "2026-12-25T09:15:00.000Z",
    actor_type: "system",
    actor_key: "mockAuditor",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "AUD-03 / AUD-07 (REQ-01)",
    related_href: "/compliance#section-audit-report",
    status: "requires_review",
    trace_id: "TRC-9038-AUD",
  },
  {
    id: "ACT-2026-010",
    event_type: "digital_twin_scenario_created",
    category: "digital_twin",
    department: "foodSafety",
    timestamp: "2026-12-24T11:45:00.000Z",
    actor_type: "user",
    actor_key: "userOpsLead",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "scen-second-facility (Baseline v2)",
    related_href: "/digital-twin",
    status: "completed",
    trace_id: "TRC-8994-TWIN",
  },
  {
    id: "ACT-2026-009",
    event_type: "regulatory_evaluation_performed",
    category: "digital_twin",
    department: "municipal",
    timestamp: "2026-12-24T11:46:00.000Z",
    actor_type: "system",
    actor_key: "twinSimulator",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "Simulated Evaluation (Baseline v2)",
    related_href: "/digital-twin",
    status: "completed",
    trace_id: "TRC-8995-SIM",
  },
  {
    id: "ACT-2026-008",
    event_type: "agent_task_failed",
    category: "agent_execution",
    department: "environment",
    timestamp: "2026-12-23T17:10:00.000Z",
    actor_type: "agent",
    actor_key: "environmentAgent",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "EXE-ENV-405",
    related_href: "/agents/environment-agent",
    status: "failed",
    trace_id: "TRC-8911-ENV",
  },
  {
    id: "ACT-2026-007",
    event_type: "agent_task_initiated",
    category: "agent_execution",
    department: "foodSafety",
    timestamp: "2026-12-23T16:35:00.000Z",
    actor_type: "agent",
    actor_key: "foodSafetyAgent",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "REQ-03 / FSSAI-State-License-2024.png",
    related_href: "/agents/food-safety-agent",
    status: "running",
    trace_id: "TRC-8904-FSSAI",
  },
  {
    id: "ACT-2026-006",
    event_type: "document_uploaded",
    category: "documents_evidence",
    department: "foodSafety",
    timestamp: "2026-12-23T16:30:00.000Z",
    actor_type: "user",
    actor_key: "userOpsLead",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "FSSAI-State-License-2024.png",
    related_href: "/documents?doc=doc-fssai-state",
    status: "completed",
    trace_id: "TRC-8901-DOC",
  },
  {
    id: "ACT-2026-005",
    event_type: "agent_task_completed",
    category: "agent_execution",
    department: "msme",
    timestamp: "2026-12-21T15:20:00.000Z",
    actor_type: "agent",
    actor_key: "msmeAgent",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "REQ-05 / COI-2022.pdf",
    related_href: "/agents/msme-agent",
    status: "completed",
    trace_id: "TRC-8852-MSME",
  },
  {
    id: "ACT-2026-004",
    event_type: "regulatory_dna_version_created",
    category: "business_dna",
    department: "gst",
    timestamp: "2026-12-20T14:15:00.000Z",
    actor_type: "user",
    actor_key: "userOpsLead",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "Regulatory DNA v2",
    related_href: "/my-business#section-version-history",
    status: "completed",
    trace_id: "TRC-8841-DNA2",
  },
  {
    id: "ACT-2026-003",
    event_type: "document_conflict_detected",
    category: "documents_evidence",
    department: "municipal",
    timestamp: "2026-12-18T14:22:00.000Z",
    actor_type: "system",
    actor_key: "evidenceCheck",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "Shop 21 vs Shop 12 (REQ-01)",
    related_href: "/documents?doc=doc-trade-license",
    status: "requires_review",
    trace_id: "TRC-8790-CONF",
  },
  {
    id: "ACT-2026-002",
    event_type: "document_verified",
    category: "documents_evidence",
    department: "msme",
    timestamp: "2026-12-10T09:20:00.000Z",
    actor_type: "system",
    actor_key: "evidenceCheck",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "COI-2022.pdf",
    related_href: "/documents?doc=doc-coi-2022",
    status: "completed",
    trace_id: "TRC-8604-VER",
  },
  {
    id: "ACT-2026-001",
    event_type: "business_profile_updated",
    category: "business_dna",
    department: null,
    timestamp: "2026-12-10T09:30:00.000Z",
    actor_type: "user",
    actor_key: "userOpsLead",
    business_id: "biz-sahyadri-naturals",
    business_name: "Sahyadri Naturals Pvt. Ltd.",
    related_reference: "Regulatory DNA v1",
    related_href: "/my-business",
    status: "completed",
    trace_id: "TRC-8601-DNA1",
  },
] as const;

export const INITIAL_AGENT_EXECUTIONS: readonly AgentExecutionRecord[] = [
  {
    task_id: "EXE-MSME-401",
    agent_key: "msme",
    task_key: "exe01",
    state: "completed",
    started_at: "2026-12-21T15:18:00.000Z",
    completed_at: "2026-12-21T15:20:00.000Z",
    related_requirement_ids: ["REQ-05"],
    evidence_references: ["COI-2022.pdf"],
    validation_outcome: "passed",
  },
  {
    task_id: "EXE-GST-402",
    agent_key: "gst",
    task_key: "exe02",
    state: "requires_review",
    started_at: "2026-12-22T11:02:00.000Z",
    completed_at: "2026-12-22T11:04:00.000Z",
    related_requirement_ids: ["REQ-02"],
    evidence_references: ["Audited-ITR-Summary-FY25.pdf"],
    validation_outcome: "conflict_detected",
  },
  {
    task_id: "EXE-FSSAI-403",
    agent_key: "foodSafety",
    task_key: "exe03",
    state: "running",
    started_at: "2026-12-23T16:35:00.000Z",
    completed_at: null,
    related_requirement_ids: ["REQ-03"],
    evidence_references: ["FSSAI-State-License-2024.png"],
    validation_outcome: "missing_evidence",
  },
  {
    task_id: "EXE-LAB-404",
    agent_key: "labour",
    task_key: "exe04",
    state: "queued",
    started_at: null,
    completed_at: null,
    related_requirement_ids: ["REQ-04"],
    evidence_references: ["Q1-Employee-Muster-Roll.pdf"],
    validation_outcome: "pending_execution",
  },
  {
    task_id: "EXE-ENV-405",
    agent_key: "environment",
    task_key: "exe05",
    state: "failed",
    started_at: "2026-12-23T17:08:00.000Z",
    completed_at: "2026-12-23T17:10:00.000Z",
    related_requirement_ids: ["REQ-06"],
    evidence_references: [],
    validation_outcome: "adapter_timeout",
  },
] as const;

export const INITIAL_NOTIFICATIONS: readonly SystemNotificationRecord[] = [
  {
    id: "notif-01",
    category: "conflicting_info",
    translation_key: "n01",
    created_at: "2026-12-25T09:15:00.000Z",
    read: false,
    dismissed: false,
    target_href: "/documents",
  },
  {
    id: "notif-02",
    category: "missing_documents",
    translation_key: "n02",
    created_at: "2026-12-24T16:00:00.000Z",
    read: false,
    dismissed: false,
    target_href: "/documents",
  },
  {
    id: "notif-03",
    category: "pending_confirmation",
    translation_key: "n03",
    created_at: "2026-12-24T10:30:00.000Z",
    read: false,
    dismissed: false,
    target_href: "/my-business",
  },
  {
    id: "notif-04",
    category: "agent_task_failed",
    translation_key: "n04",
    created_at: "2026-12-23T17:10:00.000Z",
    read: false,
    dismissed: false,
    target_href: "/activity",
  },
  {
    id: "notif-05",
    category: "expiring_evidence",
    translation_key: "n05",
    created_at: "2026-12-22T09:00:00.000Z",
    read: true,
    dismissed: false,
    target_href: "/documents?doc=doc-epf-muster",
  },
  {
    id: "notif-06",
    category: "new_unresolved_requirements",
    translation_key: "n06",
    created_at: "2026-12-21T18:00:00.000Z",
    read: true,
    dismissed: false,
    target_href: "/compliance#section-requirements",
  },
  {
    id: "notif-07",
    category: "agent_task_completed",
    translation_key: "n07",
    created_at: "2026-12-21T15:20:00.000Z",
    read: true,
    dismissed: false,
    target_href: "/agents/msme-agent",
  },
  {
    id: "notif-08",
    category: "readiness_report_available",
    translation_key: "n08",
    created_at: "2026-12-25T09:40:00.000Z",
    read: false,
    dismissed: false,
    target_href: "/compliance#section-readiness-pack",
  },
];
