import type { AgentRegistryKey } from "./agents";

export type RequirementApplicability =
  | "applicable"
  | "conditional"
  | "inapplicable"
  | "unresolved";

export type ActionTaskStatus =
  | "not_started"
  | "in_progress"
  | "completed"
  | "blocked"
  | "requires_review";

export type ActionTaskPriority = "high" | "medium" | "low";

export type AuditCheckResult =
  | "passed"
  | "failed"
  | "blocked"
  | "requires_review";

export type AuditCheckType =
  | "required_fields"
  | "evidence_availability"
  | "business_consistency"
  | "regulatory_prerequisites"
  | "source_version_validity"
  | "unsupported_claims"
  | "unresolved_conflicts";

export type DraftFieldKey =
  | "applicantLegalName"
  | "legalStructure"
  | "premisesAddress"
  | "existingRegistrationId"
  | "annualTurnover"
  | "employeeCount"
  | "productionCapacity"
  | "authorizedSignatory";

export interface RequirementRecord {
  id: string;
  translation_key: "req01" | "req02" | "req03" | "req04" | "req05" | "req06";
  department: AgentRegistryKey;
  applicability: RequirementApplicability;
  original_clause: string;
  related_gene_ids: string[];
  related_document_ids: string[];
  requires_human_review: boolean;
  completed: boolean;
}

export interface ActionPlanTaskRecord {
  id: string;
  sequence_order: number;
  translation_key: "tsk01" | "tsk02" | "tsk03" | "tsk04" | "tsk05" | "tsk06";
  department: AgentRegistryKey;
  priority: ActionTaskPriority;
  status: ActionTaskStatus;
  prerequisite_task_ids: string[];
  required_document_names: string[];
  related_requirement_id: string;
}

export interface DraftFieldEntry {
  field_key: DraftFieldKey;
  gene_id: string | null;
  value: string | null;
  source_reference: string | null;
}

export interface MockApplicationDraft {
  id: string;
  profile_id: string;
  translation_key: "muniTradeLicense" | "fssaiAmendment" | "udyamUpdate";
  department: AgentRegistryKey;
  fields: DraftFieldEntry[];
  supporting_document_ids: string[];
  updated_at: string;
}

export interface AuditCheckRecord {
  id: string;
  check_type: AuditCheckType;
  result: AuditCheckResult;
  related_evidence: string;
  related_requirement_id: string;
  critical: boolean;
}

export const ACTION_TASK_STATUSES: readonly ActionTaskStatus[] = [
  "not_started",
  "in_progress",
  "completed",
  "blocked",
  "requires_review",
] as const;

export const REQUIREMENT_APPLICABILITY_VALUES: readonly RequirementApplicability[] =
  ["applicable", "conditional", "inapplicable", "unresolved"] as const;

export const INITIAL_REQUIREMENTS: readonly RequirementRecord[] = [
  {
    id: "REQ-01",
    translation_key: "req01",
    department: "municipal",
    applicability: "unresolved",
    original_clause:
      "Illustrative Clause [ULB-TL-04]: Commercial premises unit identifier must match lease and civic tax records.",
    related_gene_ids: ["dna.operational.location_premises"],
    related_document_ids: ["doc-midc-lease", "doc-trade-license"],
    requires_human_review: true,
    completed: false,
  },
  {
    id: "REQ-02",
    translation_key: "req02",
    department: "gst",
    applicability: "applicable",
    original_clause:
      "Illustrative Clause [GST-REV-11]: Reported annual turnover figure must align across return summaries and ITR schedules.",
    related_gene_ids: [
      "dna.identity.registration_info",
      "dna.financial.annual_turnover",
    ],
    related_document_ids: ["doc-coi-2022", "doc-itr-2025"],
    requires_human_review: true,
    completed: false,
  },
  {
    id: "REQ-03",
    translation_key: "req03",
    department: "foodSafety",
    applicability: "applicable",
    original_clause:
      "Illustrative Clause [FSSAI-LIC-02]: Manufacturing unit capacity declaration required for State/Central tier confirmation.",
    related_gene_ids: [
      "dna.operational.production_capacity",
      "dna.regulatory.existing_registrations",
    ],
    related_document_ids: ["doc-fssai-state"],
    requires_human_review: false,
    completed: false,
  },
  {
    id: "REQ-04",
    translation_key: "req04",
    department: "labour",
    applicability: "conditional",
    original_clause:
      "Illustrative Clause [LAB-EPF-07]: Headcount verification determines statutory social security coverage thresholds.",
    related_gene_ids: ["dna.operational.employee_count"],
    related_document_ids: ["doc-epf-muster"],
    requires_human_review: true,
    completed: false,
  },
  {
    id: "REQ-05",
    translation_key: "req05",
    department: "msme",
    applicability: "applicable",
    original_clause:
      "Illustrative Clause [MSME-UDY-01]: Enterprise identity and Udyam registration verified against Certificate of Incorporation.",
    related_gene_ids: [
      "dna.identity.business_name",
      "dna.identity.legal_structure",
    ],
    related_document_ids: ["doc-coi-2022"],
    requires_human_review: false,
    completed: true,
  },
  {
    id: "REQ-06",
    translation_key: "req06",
    department: "environment",
    applicability: "inapplicable",
    original_clause:
      "Illustrative Clause [PCB-RED-09]: Red-category hazardous effluent clearance inapplicable under current baseline scope (mock check).",
    related_gene_ids: ["dna.operational.business_activities"],
    related_document_ids: [],
    requires_human_review: false,
    completed: true,
  },
] as const;

export const INITIAL_ACTION_PLAN_TASKS: readonly ActionPlanTaskRecord[] = [
  {
    id: "TSK-01",
    sequence_order: 1,
    translation_key: "tsk01",
    department: "municipal",
    priority: "high",
    status: "blocked",
    prerequisite_task_ids: [],
    required_document_names: [
      "MIDC-Premises-Lease-2024.pdf",
      "Municipal-Trade-License-Scan.jpg",
    ],
    related_requirement_id: "REQ-01",
  },
  {
    id: "TSK-02",
    sequence_order: 2,
    translation_key: "tsk02",
    department: "gst",
    priority: "high",
    status: "requires_review",
    prerequisite_task_ids: [],
    required_document_names: ["Audited-ITR-Summary-FY25.pdf"],
    related_requirement_id: "REQ-02",
  },
  {
    id: "TSK-03",
    sequence_order: 3,
    translation_key: "tsk03",
    department: "foodSafety",
    priority: "medium",
    status: "in_progress",
    prerequisite_task_ids: ["TSK-01"],
    required_document_names: ["FSSAI-State-License-2024.png"],
    related_requirement_id: "REQ-03",
  },
  {
    id: "TSK-04",
    sequence_order: 4,
    translation_key: "tsk04",
    department: "labour",
    priority: "medium",
    status: "not_started",
    prerequisite_task_ids: ["TSK-01"],
    required_document_names: ["Q1-Employee-Muster-Roll.pdf"],
    related_requirement_id: "REQ-04",
  },
  {
    id: "TSK-05",
    sequence_order: 5,
    translation_key: "tsk05",
    department: "msme",
    priority: "low",
    status: "completed",
    prerequisite_task_ids: [],
    required_document_names: ["COI-2022.pdf"],
    related_requirement_id: "REQ-05",
  },
  {
    id: "TSK-06",
    sequence_order: 6,
    translation_key: "tsk06",
    department: "municipal",
    priority: "high",
    status: "blocked",
    prerequisite_task_ids: ["TSK-01", "TSK-03"],
    required_document_names: [
      "MIDC-Premises-Lease-2024.pdf",
      "FSSAI-State-License-2024.png",
    ],
    related_requirement_id: "REQ-01",
  },
] as const;

export const INITIAL_MOCK_DRAFTS: readonly MockApplicationDraft[] = [
  {
    id: "DRAFT-MUNI-TL",
    profile_id: "biz-sahyadri-naturals",
    translation_key: "muniTradeLicense",
    department: "municipal",
    updated_at: "2026-12-22T12:00:00.000Z",
    supporting_document_ids: ["doc-midc-lease", "doc-trade-license"],
    fields: [
      {
        field_key: "applicantLegalName",
        gene_id: "dna.identity.business_name",
        value: "Sahyadri Naturals Pvt. Ltd.",
        source_reference: "COI-2022.pdf",
      },
      {
        field_key: "legalStructure",
        gene_id: "dna.identity.legal_structure",
        value: "Private Limited Company",
        source_reference: "MCA Master Data",
      },
      {
        field_key: "premisesAddress",
        gene_id: "dna.operational.location_premises",
        value: null,
        source_reference: null,
      },
      {
        field_key: "employeeCount",
        gene_id: "dna.operational.employee_count",
        value: "18",
        source_reference: "Q1-Employee-Muster-Roll.pdf",
      },
      {
        field_key: "authorizedSignatory",
        gene_id: "dna.identity.ownership_details",
        value: "Meera Deshmukh",
        source_reference: "User Onboarding",
      },
    ],
  },
  {
    id: "DRAFT-FSSAI-AMEND",
    profile_id: "biz-sahyadri-naturals",
    translation_key: "fssaiAmendment",
    department: "foodSafety",
    updated_at: "2026-12-23T15:00:00.000Z",
    supporting_document_ids: ["doc-fssai-state", "doc-coi-2022"],
    fields: [
      {
        field_key: "applicantLegalName",
        gene_id: "dna.identity.business_name",
        value: "Sahyadri Naturals Pvt. Ltd.",
        source_reference: "COI-2022.pdf",
      },
      {
        field_key: "existingRegistrationId",
        gene_id: "dna.regulatory.existing_registrations",
        value: "State FSSAI License",
        source_reference: "FSSAI-State-License-2024.png",
      },
      {
        field_key: "productionCapacity",
        gene_id: "dna.operational.production_capacity",
        value: null,
        source_reference: null,
      },
      {
        field_key: "premisesAddress",
        gene_id: "dna.operational.location_premises",
        value: "Plot 14, Bhosari MIDC Sector 7, Pune, Maharashtra 411026",
        source_reference: "MIDC-Premises-Lease-2024.pdf",
      },
    ],
  },
  {
    id: "DRAFT-UDYAM-UPD",
    profile_id: "biz-sahyadri-naturals",
    translation_key: "udyamUpdate",
    department: "msme",
    updated_at: "2026-12-20T10:30:00.000Z",
    supporting_document_ids: ["doc-coi-2022", "doc-itr-2025"],
    fields: [
      {
        field_key: "applicantLegalName",
        gene_id: "dna.identity.business_name",
        value: "Sahyadri Naturals Pvt. Ltd.",
        source_reference: "COI-2022.pdf",
      },
      {
        field_key: "existingRegistrationId",
        gene_id: "dna.identity.registration_info",
        value: "UDYAM-MH-26-0041928",
        source_reference: "Udyam Portal Extract",
      },
      {
        field_key: "annualTurnover",
        gene_id: "dna.financial.annual_turnover",
        value: "42.5 INR Lakhs",
        source_reference: "User Onboarding",
      },
    ],
  },
] as const;
