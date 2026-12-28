import {
  GENE_DEFINITIONS,
  type BusinessProfileRecord,
  type GeneChangeRecord,
  type GeneVerificationStatus,
  type RegulatoryGene,
} from "./regulatoryDna";

const V1_TIME = "2026-12-10T09:30:00.000Z";
const V2_TIME = "2026-12-20T14:15:00.000Z";

interface SeedGeneOverride {
  value: string | null;
  unit?: string | null;
  source_reference: string | null;
  verification_status: GeneVerificationStatus;
  last_updated: string;
  version: number;
}

const SAMPLE_GENE_OVERRIDES: Record<string, SeedGeneOverride> = {
  "dna.identity.business_name": {
    value: "Sahyadri Naturals Pvt. Ltd.",
    source_reference: "Certificate of Incorporation (U15490PN2022PTC210482)",
    verification_status: "corroborated",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.identity.ownership_details": {
    value: "Meera Deshmukh (60%), Rohan Deshmukh (40%)",
    source_reference: "User Onboarding",
    verification_status: "user_reported",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.identity.legal_structure": {
    value: "Private Limited Company",
    source_reference: "MCA Master Data",
    verification_status: "corroborated",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.identity.registration_info": {
    value: "GSTIN 27AABCS8412L1Z4 | UDYAM-MH-26-0041928",
    source_reference: "GSTN & Udyam Portal Extracts",
    verification_status: "corroborated",
    last_updated: V2_TIME,
    version: 2,
  },
  "dna.financial.annual_turnover": {
    value: "42.5",
    unit: "INR Lakhs",
    source_reference: "User Onboarding (FY 2024-25 estimate)",
    verification_status: "conflicting",
    last_updated: V2_TIME,
    version: 2,
  },
  "dna.financial.investment": {
    value: null,
    unit: "INR Lakhs",
    source_reference: null,
    verification_status: "incomplete",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.financial.reporting_period": {
    value: "FY 2024-25 (Apr 2024 - Mar 2025)",
    source_reference: "GSTR-3B Filing Period",
    verification_status: "corroborated",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.operational.business_activities": {
    value: "Cold-pressed edible oil extraction and retail packaging",
    source_reference: "User Onboarding",
    verification_status: "user_reported",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.operational.location_premises": {
    value: "Plot 14, Bhosari MIDC Sector 7, Pune, Maharashtra 411026",
    source_reference: "MIDC Lease Agreement",
    verification_status: "user_reported",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.operational.production_capacity": {
    value: null,
    unit: "Units / month",
    source_reference: null,
    verification_status: "incomplete",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.operational.employee_count": {
    value: "18",
    unit: "Employees",
    source_reference: "Q1 Attendance Register (Older record)",
    verification_status: "stale",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.regulatory.existing_registrations": {
    value: "GST Registration, Udyam MSME, State FSSAI License",
    source_reference: "Uploaded Registration Certificates",
    verification_status: "corroborated",
    last_updated: V2_TIME,
    version: 2,
  },
  "dna.regulatory.applicable_pathways": {
    value: "FSSAI State Renewal, Pune Municipal Trade License, EPF Threshold Review",
    source_reference: "User Reported Scope",
    verification_status: "user_reported",
    last_updated: V2_TIME,
    version: 2,
  },
  "dna.regulatory.requirement_status": {
    value: "Trade License renewal review pending ward verification",
    source_reference: "Prior Year Municipal Receipt",
    verification_status: "stale",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.regulatory.rule_references": {
    value: null,
    source_reference: null,
    verification_status: "incomplete",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.evidence.uploaded_documents": {
    value: "4",
    unit: "Documents",
    source_reference: "Local Document Vault Reference",
    verification_status: "corroborated",
    last_updated: V2_TIME,
    version: 2,
  },
  "dna.evidence.document_references": {
    value: "COI-2022.pdf, GST-Cert-2024.pdf, Udyam-2024.pdf, FSSAI-State.pdf",
    source_reference: "Document Index",
    verification_status: "corroborated",
    last_updated: V2_TIME,
    version: 2,
  },
  "dna.evidence.verification_summary": {
    value: "4 documents indexed; 1 turnover discrepancy flagged for review",
    source_reference: "Evidence Reconciliation Check",
    verification_status: "corroborated",
    last_updated: V2_TIME,
    version: 2,
  },
  "dna.evidence.conflict_outdated_notes": {
    value: "Reported turnover (42.5L) differs from extracted ITR summary (48.2L); employee count older than 90 days",
    source_reference: "Evidence Consistency Check",
    verification_status: "conflicting",
    last_updated: V2_TIME,
    version: 2,
  },
};

function buildGenesFromOverrides(
  overrides: Record<string, SeedGeneOverride>
): Record<string, RegulatoryGene> {
  const genes: Record<string, RegulatoryGene> = {};
  for (const def of GENE_DEFINITIONS) {
    const override = overrides[def.gene_id];
    genes[def.gene_id] = {
      gene_id: def.gene_id,
      category: def.category,
      field_key: def.field_key,
      value: override ? override.value : null,
      unit: override?.unit !== undefined ? override.unit : def.default_unit,
      source_reference: override ? override.source_reference : null,
      verification_status: override
        ? override.verification_status
        : "incomplete",
      last_updated: override ? override.last_updated : V1_TIME,
      version: override ? override.version : 1,
    };
  }
  return genes;
}

const V2_GENES = buildGenesFromOverrides(SAMPLE_GENE_OVERRIDES);

const V1_GENES: Record<string, RegulatoryGene> = {
  ...V2_GENES,
  "dna.identity.registration_info": {
    ...V2_GENES["dna.identity.registration_info"],
    value: "GSTIN 27AABCS8412L1Z4",
    source_reference: "User Onboarding",
    verification_status: "user_reported",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.financial.annual_turnover": {
    ...V2_GENES["dna.financial.annual_turnover"],
    value: "42.5",
    source_reference: "User Onboarding",
    verification_status: "user_reported",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.regulatory.existing_registrations": {
    ...V2_GENES["dna.regulatory.existing_registrations"],
    value: "GST Registration",
    source_reference: "User Onboarding",
    verification_status: "user_reported",
    last_updated: V1_TIME,
    version: 1,
  },
  "dna.evidence.uploaded_documents": {
    ...V2_GENES["dna.evidence.uploaded_documents"],
    value: "2",
    last_updated: V1_TIME,
    version: 1,
  },
};

const V1_DIFF: GeneChangeRecord[] = Object.values(V1_GENES)
  .filter((g) => g.value !== null)
  .map((g) => ({
    gene_id: g.gene_id,
    field_key: g.field_key,
    category: g.category,
    previous_value: null,
    new_value: g.value,
    previous_unit: g.unit,
    new_unit: g.unit,
    previous_status: "incomplete",
    new_status: g.verification_status,
  }));

const V2_DIFF: GeneChangeRecord[] = [
  {
    gene_id: "dna.identity.registration_info",
    field_key: "registrationInfo",
    category: "identity",
    previous_value: "GSTIN 27AABCS8412L1Z4",
    new_value: "GSTIN 27AABCS8412L1Z4 | UDYAM-MH-26-0041928",
    previous_unit: null,
    new_unit: null,
    previous_status: "user_reported",
    new_status: "corroborated",
  },
  {
    gene_id: "dna.financial.annual_turnover",
    field_key: "annualTurnover",
    category: "financial",
    previous_value: "42.5",
    new_value: "42.5",
    previous_unit: "INR Lakhs",
    new_unit: "INR Lakhs",
    previous_status: "user_reported",
    new_status: "conflicting",
  },
  {
    gene_id: "dna.regulatory.existing_registrations",
    field_key: "existingRegistrations",
    category: "regulatory",
    previous_value: "GST Registration",
    new_value: "GST Registration, Udyam MSME, State FSSAI License",
    previous_unit: null,
    new_unit: null,
    previous_status: "user_reported",
    new_status: "corroborated",
  },
  {
    gene_id: "dna.evidence.uploaded_documents",
    field_key: "uploadedDocuments",
    category: "evidence",
    previous_value: "2",
    new_value: "4",
    previous_unit: "Documents",
    new_unit: "Documents",
    previous_status: "corroborated",
    new_status: "corroborated",
  },
];

export const INITIAL_BUSINESS_PROFILES: readonly BusinessProfileRecord[] = [
  {
    id: "biz-sahyadri-naturals",
    industry_category_id: "food-and-beverage",
    operating_status: "active",
    current_version: 2,
    created_at: V1_TIME,
    updated_at: V2_TIME,
    genes: V2_GENES,
    snapshots: [
      {
        version: 2,
        created_at: V2_TIME,
        summary_key: "v2SeedSummary",
        diff: V2_DIFF,
        genes_snapshot: V2_GENES,
      },
      {
        version: 1,
        created_at: V1_TIME,
        summary_key: "v1SeedSummary",
        diff: V1_DIFF,
        genes_snapshot: V1_GENES,
      },
    ],
    extracted_candidates: [
      {
        id: "ext-turnover-itr",
        gene_id: "dna.financial.annual_turnover",
        proposed_value: "48.2",
        proposed_unit: "INR Lakhs",
        source_reference: "Audited ITR Summary FY 2024-25",
        proposed_status: "corroborated",
        extracted_at: "2026-12-22T11:00:00.000Z",
      },
      {
        id: "ext-capacity-form",
        gene_id: "dna.operational.production_capacity",
        proposed_value: "12000",
        proposed_unit: "Units / month",
        source_reference: "FSSAI Form-B Premises Declaration",
        proposed_status: "corroborated",
        extracted_at: "2026-12-23T16:40:00.000Z",
      },
    ],
    consents: [
      {
        id: "consent-gst-mediation",
        scope_key: "gstIdentityFinancial",
        purpose_key: "gstMediationPurpose",
        authorized_access_key: "gstAgentWorkspace",
        status: "active",
        expires_at: "2027-06-30",
        revoked_at: null,
      },
      {
        id: "consent-fssai-renewal",
        scope_key: "fssaiOperationalEvidence",
        purpose_key: "fssaiRenewalPurpose",
        authorized_access_key: "foodSafetyAgentWorkspace",
        status: "expiring_soon",
        expires_at: "2027-01-15",
        revoked_at: null,
      },
      {
        id: "consent-msme-samadhaan",
        scope_key: "msmeRegistrationFinancial",
        purpose_key: "msmeFilingPurpose",
        authorized_access_key: "msmeAgentWorkspace",
        status: "active",
        expires_at: "2027-09-30",
        revoked_at: null,
      },
    ],
  },
];
