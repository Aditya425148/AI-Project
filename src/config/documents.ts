export type DocumentCategory =
  | "business_identity"
  | "financial_documents"
  | "registration_licences"
  | "operational_documents"
  | "property_premises"
  | "employee_documents"
  | "other_documents";

export type DocumentVerificationStatus =
  | "uploaded"
  | "processing"
  | "verified"
  | "incomplete"
  | "conflicting"
  | "rejected"
  | "expired";

export type SupportedDocumentExtension = "PDF" | "JPG" | "JPEG" | "PNG";

export type ExtractionConfidenceLevel = "high" | "medium" | "low";

export type DocumentConflictStatus =
  | "open"
  | "clarification_requested"
  | "resolved";

export interface MockExtractedField {
  id: string;
  label_key?: string;
  custom_label?: string;
  target_gene_id: string | null;
  extracted_value: string;
  unit: string | null;
  page_reference: string;
  confidence: ExtractionConfidenceLevel;
  confidence_score: number;
  contradictory: boolean;
  confirmed_to_dna: boolean;
}

export interface DocumentHistoryEntry {
  id: string;
  timestamp: string;
  action_key:
    | "uploaded"
    | "status_changed"
    | "renamed"
    | "gene_associated"
    | "extraction_confirmed"
    | "conflict_flagged";
  detail?: string;
}

export interface EvidenceDocumentRecord {
  id: string;
  profile_id: string;
  name: string;
  category: DocumentCategory;
  uploaded_at: string;
  file_type: SupportedDocumentExtension;
  size_bytes: number;
  verification_status: DocumentVerificationStatus;
  related_gene_ids: string[];
  preview_data_url: string | null;
  preview_excerpt?: string;
  extracted_fields: MockExtractedField[];
  missing_or_unreadable_keys: string[];
  history: DocumentHistoryEntry[];
}

export interface DocumentConflictRecord {
  id: string;
  profile_id: string;
  gene_id: string;
  status: DocumentConflictStatus;
  clarification_note: string | null;
  resolved_note: string | null;
  resolved_at: string | null;
  value_a: string;
  document_a_id: string;
  document_a_name: string;
  page_a: string;
  value_b: string;
  document_b_id: string;
  document_b_name: string;
  page_b: string;
}

export const DOCUMENT_CATEGORIES: readonly DocumentCategory[] = [
  "business_identity",
  "financial_documents",
  "registration_licences",
  "operational_documents",
  "property_premises",
  "employee_documents",
  "other_documents",
] as const;

export const DOCUMENT_STATUSES: readonly DocumentVerificationStatus[] = [
  "uploaded",
  "processing",
  "verified",
  "incomplete",
  "conflicting",
  "rejected",
  "expired",
] as const;

export const SUPPORTED_FILE_EXTENSIONS: readonly SupportedDocumentExtension[] = [
  "PDF",
  "JPG",
  "JPEG",
  "PNG",
] as const;

export function parseSupportedExtension(
  filename: string,
  mimeType: string
): SupportedDocumentExtension | null {
  const lower = filename.trim().toLowerCase();
  if (lower.endsWith(".pdf") || mimeType === "application/pdf") return "PDF";
  if (lower.endsWith(".jpeg")) return "JPEG";
  if (lower.endsWith(".jpg") || mimeType === "image/jpeg") return "JPG";
  if (lower.endsWith(".png") || mimeType === "image/png") return "PNG";
  return null;
}

export const INITIAL_DOCUMENTS: readonly EvidenceDocumentRecord[] = [
  {
    id: "doc-coi-2022",
    profile_id: "biz-sahyadri-naturals",
    name: "COI-2022.pdf",
    category: "business_identity",
    uploaded_at: "2026-12-10T09:15:00.000Z",
    file_type: "PDF",
    size_bytes: 428_540,
    verification_status: "verified",
    related_gene_ids: [
      "dna.identity.business_name",
      "dna.identity.legal_structure",
    ],
    preview_data_url: null,
    preview_excerpt:
      "Certificate of Incorporation | CIN: U15490PN2022PTC210482 | Sahyadri Naturals Private Limited | Registered Office: Pune, Maharashtra",
    extracted_fields: [
      {
        id: "ext-coi-1",
        target_gene_id: "dna.identity.business_name",
        extracted_value: "Sahyadri Naturals Pvt. Ltd.",
        unit: null,
        page_reference: "Page 1, Header",
        confidence: "high",
        confidence_score: 0.97,
        contradictory: false,
        confirmed_to_dna: true,
      },
      {
        id: "ext-coi-2",
        target_gene_id: "dna.identity.legal_structure",
        extracted_value: "Private Limited Company",
        unit: null,
        page_reference: "Page 1, Clause 2",
        confidence: "high",
        confidence_score: 0.95,
        contradictory: false,
        confirmed_to_dna: true,
      },
    ],
    missing_or_unreadable_keys: [],
    history: [
      {
        id: "h-coi-1",
        timestamp: "2026-12-10T09:15:00.000Z",
        action_key: "uploaded",
      },
      {
        id: "h-coi-2",
        timestamp: "2026-12-10T09:20:00.000Z",
        action_key: "status_changed",
        detail: "Verified",
      },
    ],
  },
  {
    id: "doc-midc-lease",
    profile_id: "biz-sahyadri-naturals",
    name: "MIDC-Premises-Lease-2024.pdf",
    category: "property_premises",
    uploaded_at: "2026-12-15T11:30:00.000Z",
    file_type: "PDF",
    size_bytes: 1_184_200,
    verification_status: "conflicting",
    related_gene_ids: ["dna.operational.location_premises"],
    preview_data_url: null,
    preview_excerpt:
      "Commercial Lease Deed | Unit Reference: Shop 21, Plot 14, Bhosari MIDC Sector 7, Pune 411026 | Term: 36 Months",
    extracted_fields: [
      {
        id: "ext-lease-1",
        target_gene_id: "dna.operational.location_premises",
        extracted_value:
          "Shop 21, Plot 14, Bhosari MIDC Sector 7, Pune, Maharashtra 411026",
        unit: null,
        page_reference: "Page 1, Schedule A",
        confidence: "high",
        confidence_score: 0.92,
        contradictory: true,
        confirmed_to_dna: false,
      },
    ],
    missing_or_unreadable_keys: ["stampDutySealDate"],
    history: [
      {
        id: "h-lease-1",
        timestamp: "2026-12-15T11:30:00.000Z",
        action_key: "uploaded",
      },
      {
        id: "h-lease-2",
        timestamp: "2026-12-15T11:45:00.000Z",
        action_key: "conflict_flagged",
      },
    ],
  },
  {
    id: "doc-trade-license",
    profile_id: "biz-sahyadri-naturals",
    name: "Municipal-Trade-License-Scan.jpg",
    category: "registration_licences",
    uploaded_at: "2026-12-18T14:10:00.000Z",
    file_type: "JPG",
    size_bytes: 612_880,
    verification_status: "conflicting",
    related_gene_ids: [
      "dna.operational.location_premises",
      "dna.regulatory.existing_registrations",
    ],
    preview_data_url: null,
    preview_excerpt:
      "Municipal Trade License Renewal Copy | Premises: Shop 12, Plot 14, Bhosari MIDC Sector 7, Pune 411026 | Ward 4",
    extracted_fields: [
      {
        id: "ext-tl-1",
        target_gene_id: "dna.operational.location_premises",
        extracted_value:
          "Shop 12, Plot 14, Bhosari MIDC Sector 7, Pune, Maharashtra 411026",
        unit: null,
        page_reference: "Page 1, Box 3",
        confidence: "medium",
        confidence_score: 0.78,
        contradictory: true,
        confirmed_to_dna: false,
      },
    ],
    missing_or_unreadable_keys: ["wardOfficerSignatureFaint"],
    history: [
      {
        id: "h-tl-1",
        timestamp: "2026-12-18T14:10:00.000Z",
        action_key: "uploaded",
      },
      {
        id: "h-tl-2",
        timestamp: "2026-12-18T14:22:00.000Z",
        action_key: "conflict_flagged",
      },
    ],
  },
  {
    id: "doc-itr-2025",
    profile_id: "biz-sahyadri-naturals",
    name: "Audited-ITR-Summary-FY25.pdf",
    category: "financial_documents",
    uploaded_at: "2026-12-22T10:55:00.000Z",
    file_type: "PDF",
    size_bytes: 845_120,
    verification_status: "incomplete",
    related_gene_ids: [
      "dna.financial.annual_turnover",
      "dna.financial.reporting_period",
    ],
    preview_data_url: null,
    preview_excerpt:
      "Income Tax Return Acknowledgement Extract | Assessment Year 2025-26 | Gross Turnover Reported: 48.2 INR Lakhs",
    extracted_fields: [
      {
        id: "ext-itr-1",
        target_gene_id: "dna.financial.annual_turnover",
        extracted_value: "48.2",
        unit: "INR Lakhs",
        page_reference: "Page 2, Schedule BP",
        confidence: "high",
        confidence_score: 0.91,
        contradictory: true,
        confirmed_to_dna: false,
      },
      {
        id: "ext-itr-2",
        target_gene_id: "dna.financial.investment",
        extracted_value: "19.5",
        unit: "INR Lakhs",
        page_reference: "Page 4, Fixed Assets",
        confidence: "medium",
        confidence_score: 0.74,
        contradictory: false,
        confirmed_to_dna: false,
      },
    ],
    missing_or_unreadable_keys: ["auditorUdinAnnexMissing"],
    history: [
      {
        id: "h-itr-1",
        timestamp: "2026-12-22T10:55:00.000Z",
        action_key: "uploaded",
      },
    ],
  },
  {
    id: "doc-fssai-state",
    profile_id: "biz-sahyadri-naturals",
    name: "FSSAI-State-License-2024.png",
    category: "registration_licences",
    uploaded_at: "2026-12-23T16:30:00.000Z",
    file_type: "PNG",
    size_bytes: 514_020,
    verification_status: "processing",
    related_gene_ids: [
      "dna.regulatory.existing_registrations",
      "dna.operational.production_capacity",
    ],
    preview_data_url: null,
    preview_excerpt:
      "FSSAI State License Certificate | Category: Edible Oils & Fats | Stated Capacity: 12000 Units / month",
    extracted_fields: [
      {
        id: "ext-fssai-1",
        target_gene_id: "dna.operational.production_capacity",
        extracted_value: "12000",
        unit: "Units / month",
        page_reference: "Page 1, Form-B Summary",
        confidence: "medium",
        confidence_score: 0.81,
        contradictory: false,
        confirmed_to_dna: false,
      },
    ],
    missing_or_unreadable_keys: [],
    history: [
      {
        id: "h-fssai-1",
        timestamp: "2026-12-23T16:30:00.000Z",
        action_key: "uploaded",
      },
    ],
  },
  {
    id: "doc-epf-muster",
    profile_id: "biz-sahyadri-naturals",
    name: "Q1-Employee-Muster-Roll.pdf",
    category: "employee_documents",
    uploaded_at: "2026-10-05T08:45:00.000Z",
    file_type: "PDF",
    size_bytes: 302_400,
    verification_status: "expired",
    related_gene_ids: ["dna.operational.employee_count"],
    preview_data_url: null,
    preview_excerpt:
      "Quarterly Attendance & Muster Register | Headcount Total: 18 Employees | Period Ended: Q1",
    extracted_fields: [
      {
        id: "ext-epf-1",
        target_gene_id: "dna.operational.employee_count",
        extracted_value: "18",
        unit: "Employees",
        page_reference: "Page 1, Summary Row",
        confidence: "high",
        confidence_score: 0.89,
        contradictory: false,
        confirmed_to_dna: false,
      },
    ],
    missing_or_unreadable_keys: [],
    history: [
      {
        id: "h-epf-1",
        timestamp: "2026-10-05T08:45:00.000Z",
        action_key: "uploaded",
      },
      {
        id: "h-epf-2",
        timestamp: "2026-12-20T00:00:00.000Z",
        action_key: "status_changed",
        detail: "Expired",
      },
    ],
  },
];

export const INITIAL_DOCUMENT_CONFLICTS: readonly DocumentConflictRecord[] = [
  {
    id: "conf-shop-number",
    profile_id: "biz-sahyadri-naturals",
    gene_id: "dna.operational.location_premises",
    status: "open",
    clarification_note: null,
    resolved_note: null,
    resolved_at: null,
    value_a: "Shop 21, Plot 14, Bhosari MIDC Sector 7, Pune 411026",
    document_a_id: "doc-midc-lease",
    document_a_name: "MIDC-Premises-Lease-2024.pdf",
    page_a: "Page 1, Schedule A",
    value_b: "Shop 12, Plot 14, Bhosari MIDC Sector 7, Pune 411026",
    document_b_id: "doc-trade-license",
    document_b_name: "Municipal-Trade-License-Scan.jpg",
    page_b: "Page 1, Box 3",
  },
  {
    id: "conf-turnover-itr",
    profile_id: "biz-sahyadri-naturals",
    gene_id: "dna.financial.annual_turnover",
    status: "open",
    clarification_note: null,
    resolved_note: null,
    resolved_at: null,
    value_a: "42.5 INR Lakhs (User Onboarding Estimate)",
    document_a_id: "doc-coi-2022",
    document_a_name: "COI-2022.pdf",
    page_a: "Onboarding Record",
    value_b: "48.2 INR Lakhs (ITR Schedule BP)",
    document_b_id: "doc-itr-2025",
    document_b_name: "Audited-ITR-Summary-FY25.pdf",
    page_b: "Page 2, Schedule BP",
  },
];
