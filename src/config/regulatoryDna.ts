import type { BusinessCategoryId } from "./categories";

export type DnaCategory =
  | "identity"
  | "financial"
  | "operational"
  | "regulatory"
  | "evidence";

export type GeneVerificationStatus =
  | "user_reported"
  | "corroborated"
  | "incomplete"
  | "conflicting"
  | "stale";

export type BusinessOperatingStatus =
  | "active"
  | "pre_operational"
  | "seasonal"
  | "under_review";

export type ConsentStatus = "active" | "expiring_soon" | "revoked" | "expired";

export type GeneFieldKey =
  | "businessName"
  | "ownershipDetails"
  | "legalStructure"
  | "registrationInfo"
  | "annualTurnover"
  | "investment"
  | "reportingPeriod"
  | "businessActivities"
  | "locationPremises"
  | "productionCapacity"
  | "employeeCount"
  | "existingRegistrations"
  | "applicablePathways"
  | "requirementStatus"
  | "ruleReferences"
  | "uploadedDocuments"
  | "documentReferences"
  | "verificationSummary"
  | "conflictOutdatedNotes";

export interface GeneDefinition {
  gene_id: string;
  category: DnaCategory;
  field_key: GeneFieldKey;
  default_unit: string | null;
}

export interface RegulatoryGene {
  gene_id: string;
  category: DnaCategory;
  field_key: GeneFieldKey;
  value: string | null;
  unit: string | null;
  source_reference: string | null;
  verification_status: GeneVerificationStatus;
  last_updated: string;
  version: number;
}

export interface GeneChangeRecord {
  gene_id: string;
  field_key: GeneFieldKey;
  category: DnaCategory;
  previous_value: string | null;
  new_value: string | null;
  previous_unit: string | null;
  new_unit: string | null;
  previous_status: GeneVerificationStatus;
  new_status: GeneVerificationStatus;
}

export interface RegulatoryDnaSnapshot {
  version: number;
  created_at: string;
  summary_key?: string;
  custom_summary?: string;
  diff: GeneChangeRecord[];
  genes_snapshot: Record<string, RegulatoryGene>;
}

export interface ExtractedGeneCandidate {
  id: string;
  gene_id: string;
  proposed_value: string;
  proposed_unit: string | null;
  source_reference: string;
  proposed_status: GeneVerificationStatus;
  extracted_at: string;
}

export interface ConsentGrantRecord {
  id: string;
  scope_key: string;
  custom_scope?: string;
  purpose_key: string;
  authorized_access_key: string;
  status: ConsentStatus;
  expires_at: string;
  revoked_at: string | null;
}

export interface BusinessProfileRecord {
  id: string;
  industry_category_id: BusinessCategoryId;
  operating_status: BusinessOperatingStatus;
  current_version: number;
  created_at: string;
  updated_at: string;
  genes: Record<string, RegulatoryGene>;
  snapshots: RegulatoryDnaSnapshot[];
  extracted_candidates: ExtractedGeneCandidate[];
  consents: ConsentGrantRecord[];
}

export const DNA_CATEGORIES: readonly DnaCategory[] = [
  "identity",
  "financial",
  "operational",
  "regulatory",
  "evidence",
] as const;

export const GENE_DEFINITIONS: readonly GeneDefinition[] = [
  // Identity
  {
    gene_id: "dna.identity.business_name",
    category: "identity",
    field_key: "businessName",
    default_unit: null,
  },
  {
    gene_id: "dna.identity.ownership_details",
    category: "identity",
    field_key: "ownershipDetails",
    default_unit: null,
  },
  {
    gene_id: "dna.identity.legal_structure",
    category: "identity",
    field_key: "legalStructure",
    default_unit: null,
  },
  {
    gene_id: "dna.identity.registration_info",
    category: "identity",
    field_key: "registrationInfo",
    default_unit: null,
  },

  // Financial
  {
    gene_id: "dna.financial.annual_turnover",
    category: "financial",
    field_key: "annualTurnover",
    default_unit: "INR Lakhs",
  },
  {
    gene_id: "dna.financial.investment",
    category: "financial",
    field_key: "investment",
    default_unit: "INR Lakhs",
  },
  {
    gene_id: "dna.financial.reporting_period",
    category: "financial",
    field_key: "reportingPeriod",
    default_unit: null,
  },

  // Operational
  {
    gene_id: "dna.operational.business_activities",
    category: "operational",
    field_key: "businessActivities",
    default_unit: null,
  },
  {
    gene_id: "dna.operational.location_premises",
    category: "operational",
    field_key: "locationPremises",
    default_unit: null,
  },
  {
    gene_id: "dna.operational.production_capacity",
    category: "operational",
    field_key: "productionCapacity",
    default_unit: "Units / month",
  },
  {
    gene_id: "dna.operational.employee_count",
    category: "operational",
    field_key: "employeeCount",
    default_unit: "Employees",
  },

  // Regulatory
  {
    gene_id: "dna.regulatory.existing_registrations",
    category: "regulatory",
    field_key: "existingRegistrations",
    default_unit: null,
  },
  {
    gene_id: "dna.regulatory.applicable_pathways",
    category: "regulatory",
    field_key: "applicablePathways",
    default_unit: null,
  },
  {
    gene_id: "dna.regulatory.requirement_status",
    category: "regulatory",
    field_key: "requirementStatus",
    default_unit: null,
  },
  {
    gene_id: "dna.regulatory.rule_references",
    category: "regulatory",
    field_key: "ruleReferences",
    default_unit: null,
  },

  // Evidence
  {
    gene_id: "dna.evidence.uploaded_documents",
    category: "evidence",
    field_key: "uploadedDocuments",
    default_unit: "Documents",
  },
  {
    gene_id: "dna.evidence.document_references",
    category: "evidence",
    field_key: "documentReferences",
    default_unit: null,
  },
  {
    gene_id: "dna.evidence.verification_summary",
    category: "evidence",
    field_key: "verificationSummary",
    default_unit: null,
  },
  {
    gene_id: "dna.evidence.conflict_outdated_notes",
    category: "evidence",
    field_key: "conflictOutdatedNotes",
    default_unit: null,
  },
] as const;

export const GENE_STATUS_VALUES: readonly GeneVerificationStatus[] = [
  "corroborated",
  "user_reported",
  "incomplete",
  "conflicting",
  "stale",
] as const;

export const OPERATING_STATUS_VALUES: readonly BusinessOperatingStatus[] = [
  "active",
  "pre_operational",
  "seasonal",
  "under_review",
] as const;
