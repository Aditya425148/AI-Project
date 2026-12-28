import type { AgentRegistryKey } from "./agents";
import type { BusinessProfileRecord, GeneFieldKey } from "./regulatoryDna";

export type PremisesTransitionMode =
  | "unchanged"
  | "home_to_commercial"
  | "add_location"
  | "custom";

export type ScenarioStatus = "draft" | "evaluated";

export interface ScenarioProposedChanges {
  annual_turnover: string | null;
  investment: string | null;
  production_capacity: string | null;
  premises_mode: PremisesTransitionMode;
  location_premises: string | null;
  additional_locations_count: number;
  employee_count: string | null;
  business_activities: string | null;
}

export interface ScenarioChangedFact {
  gene_id: string;
  field_key: GeneFieldKey;
  baseline_value: string | null;
  proposed_value: string | null;
  unit: string | null;
}

export type SimulatedRequirementKey =
  | "gstThresholdReview"
  | "msmeTierReview"
  | "epfEsicApplicability"
  | "commercialTradeLicense"
  | "multiLocationRegistrations"
  | "spcbCapacityConsent"
  | "fssaiPremisesCapacity"
  | "activityScopeAmendment";

export type SimulatedNoLongerAppliesKey =
  | "gstCompositionReduction"
  | "factoryThresholdBelowLimit";

export type SimulatedEvidenceKey =
  | "provisionalTurnoverStatement"
  | "capitalInvestmentSchedule"
  | "commercialLeaseAndFireNoc"
  | "branchAddressProof"
  | "updatedEmployeeMusterRoll"
  | "machineryCapacityLayout"
  | "revisedProcessDescription";

export interface SimulatedEvaluationResult {
  evaluated_at: string;
  baseline_version: number;
  changed_facts: ScenarioChangedFact[];
  affected_departments: AgentRegistryKey[];
  potential_requirements: SimulatedRequirementKey[];
  no_longer_applicable_requirements: SimulatedNoLongerAppliesKey[];
  missing_information_keys: GeneFieldKey[];
  additional_evidence_keys: SimulatedEvidenceKey[];
  reusable_documents: string[];
  unresolved_condition_keys: string[];
}

export interface DigitalTwinScenario {
  id: string;
  profile_id: string;
  baseline_version: number;
  title_key?: "commercialExpansion" | "secondFacility";
  custom_title?: string;
  description_key?: "commercialExpansionDesc" | "secondFacilityDesc";
  custom_description?: string;
  proposed_changes: ScenarioProposedChanges;
  created_at: string;
  updated_at: string;
  status: ScenarioStatus;
  evaluation: SimulatedEvaluationResult | null;
}

export const PREMISES_MODES: readonly PremisesTransitionMode[] = [
  "unchanged",
  "home_to_commercial",
  "add_location",
  "custom",
] as const;

export function createBaselineProposedChanges(
  profile: BusinessProfileRecord
): ScenarioProposedChanges {
  return {
    annual_turnover: profile.genes["dna.financial.annual_turnover"]?.value ?? null,
    investment: profile.genes["dna.financial.investment"]?.value ?? null,
    production_capacity:
      profile.genes["dna.operational.production_capacity"]?.value ?? null,
    premises_mode: "unchanged",
    location_premises:
      profile.genes["dna.operational.location_premises"]?.value ?? null,
    additional_locations_count: 0,
    employee_count:
      profile.genes["dna.operational.employee_count"]?.value ?? null,
    business_activities:
      profile.genes["dna.operational.business_activities"]?.value ?? null,
  };
}

function normalizeStr(value: string | null): string | null {
  if (value === null) return null;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function parseNumericValue(value: string | null): number | null {
  if (!value) return null;
  const parsed = Number.parseFloat(value.replace(/,/g, ""));
  return Number.isFinite(parsed) ? parsed : null;
}

/**
 * Deterministic frontend simulation builder.
 * Produces structured mock evaluation outputs without executing real legal rules.
 */
export function runSimulatedEvaluation(
  profile: BusinessProfileRecord,
  changes: ScenarioProposedChanges,
  evaluatedAtIso: string
): SimulatedEvaluationResult {
  const changedFacts: ScenarioChangedFact[] = [];
  const deptSet = new Set<AgentRegistryKey>();
  const reqSet = new Set<SimulatedRequirementKey>();
  const noLongerSet = new Set<SimulatedNoLongerAppliesKey>();
  const evidenceSet = new Set<SimulatedEvidenceKey>();

  const checkGene = (
    geneId: string,
    fieldKey: GeneFieldKey,
    proposedRaw: string | null,
    unit: string | null
  ): boolean => {
    const baselineVal = normalizeStr(profile.genes[geneId]?.value ?? null);
    const proposedVal = normalizeStr(proposedRaw);
    if (baselineVal !== proposedVal) {
      changedFacts.push({
        gene_id: geneId,
        field_key: fieldKey,
        baseline_value: baselineVal,
        proposed_value: proposedVal,
        unit,
      });
      return true;
    }
    return false;
  };

  const turnoverChanged = checkGene(
    "dna.financial.annual_turnover",
    "annualTurnover",
    changes.annual_turnover,
    "INR Lakhs"
  );
  if (turnoverChanged) {
    deptSet.add("gst");
    deptSet.add("msme");
    reqSet.add("gstThresholdReview");
    reqSet.add("msmeTierReview");
    evidenceSet.add("provisionalTurnoverStatement");

    const baseNum = parseNumericValue(
      profile.genes["dna.financial.annual_turnover"]?.value ?? null
    );
    const nextNum = parseNumericValue(changes.annual_turnover);
    if (baseNum !== null && nextNum !== null && nextNum < baseNum) {
      noLongerSet.add("gstCompositionReduction");
    }
  }

  const investmentChanged = checkGene(
    "dna.financial.investment",
    "investment",
    changes.investment,
    "INR Lakhs"
  );
  if (investmentChanged) {
    deptSet.add("msme");
    reqSet.add("msmeTierReview");
    evidenceSet.add("capitalInvestmentSchedule");
  }

  const capacityChanged = checkGene(
    "dna.operational.production_capacity",
    "productionCapacity",
    changes.production_capacity,
    "Units / month"
  );
  if (capacityChanged) {
    deptSet.add("environment");
    deptSet.add("foodSafety");
    reqSet.add("spcbCapacityConsent");
    reqSet.add("fssaiPremisesCapacity");
    evidenceSet.add("machineryCapacityLayout");
  }

  const locationChanged = checkGene(
    "dna.operational.location_premises",
    "locationPremises",
    changes.location_premises,
    null
  );
  if (
    locationChanged ||
    changes.premises_mode !== "unchanged" ||
    changes.additional_locations_count > 0
  ) {
    if (
      !locationChanged &&
      (changes.premises_mode !== "unchanged" ||
        changes.additional_locations_count > 0)
    ) {
      const baseLoc = normalizeStr(
        profile.genes["dna.operational.location_premises"]?.value ?? null
      );
      changedFacts.push({
        gene_id: "dna.operational.location_premises",
        field_key: "locationPremises",
        baseline_value: baseLoc,
        proposed_value:
          changes.additional_locations_count > 0
            ? `${baseLoc ?? ""} (+${changes.additional_locations_count})`.trim()
            : baseLoc,
        unit: null,
      });
    }

    deptSet.add("municipal");
    deptSet.add("gst");
    deptSet.add("foodSafety");
    if (changes.premises_mode === "home_to_commercial") {
      reqSet.add("commercialTradeLicense");
      evidenceSet.add("commercialLeaseAndFireNoc");
    }
    if (
      changes.premises_mode === "add_location" ||
      changes.additional_locations_count > 0
    ) {
      reqSet.add("multiLocationRegistrations");
      evidenceSet.add("branchAddressProof");
    }
    if (changes.premises_mode === "custom" && locationChanged) {
      reqSet.add("commercialTradeLicense");
      evidenceSet.add("commercialLeaseAndFireNoc");
    }
  }

  const employeesChanged = checkGene(
    "dna.operational.employee_count",
    "employeeCount",
    changes.employee_count,
    "Employees"
  );
  if (employeesChanged) {
    deptSet.add("labour");
    reqSet.add("epfEsicApplicability");
    evidenceSet.add("updatedEmployeeMusterRoll");

    const baseEmp = parseNumericValue(
      profile.genes["dna.operational.employee_count"]?.value ?? null
    );
    const nextEmp = parseNumericValue(changes.employee_count);
    if (baseEmp !== null && nextEmp !== null && nextEmp < 10 && baseEmp >= 10) {
      noLongerSet.add("factoryThresholdBelowLimit");
    }
  }

  const activityChanged = checkGene(
    "dna.operational.business_activities",
    "businessActivities",
    changes.business_activities,
    null
  );
  if (activityChanged) {
    deptSet.add("municipal");
    deptSet.add("environment");
    reqSet.add("activityScopeAmendment");
    evidenceSet.add("revisedProcessDescription");
  }

  const missingInfoKeys: GeneFieldKey[] = [];
  const trackMissing = (geneId: string, overrideVal: string | null) => {
    const val = normalizeStr(overrideVal ?? profile.genes[geneId]?.value ?? null);
    const gene = profile.genes[geneId];
    if (val === null && gene) {
      missingInfoKeys.push(gene.field_key);
    }
  };

  trackMissing("dna.financial.annual_turnover", changes.annual_turnover);
  trackMissing("dna.financial.investment", changes.investment);
  trackMissing("dna.operational.production_capacity", changes.production_capacity);
  trackMissing("dna.operational.employee_count", changes.employee_count);
  trackMissing("dna.regulatory.rule_references", null);

  const reusableDocsRaw =
    profile.genes["dna.evidence.document_references"]?.value ?? null;
  const reusableDocuments = reusableDocsRaw
    ? reusableDocsRaw
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
    : [];

  const unresolvedKeys: string[] = [];
  for (const gene of Object.values(profile.genes)) {
    if (gene.verification_status === "conflicting") {
      unresolvedKeys.push(`conflict:${gene.field_key}`);
    } else if (gene.verification_status === "stale") {
      unresolvedKeys.push(`stale:${gene.field_key}`);
    }
  }
  if (profile.extracted_candidates.length > 0) {
    unresolvedKeys.push("pending_extracted_reviews");
  }

  return {
    evaluated_at: evaluatedAtIso,
    baseline_version: profile.current_version,
    changed_facts: changedFacts,
    affected_departments: Array.from(deptSet),
    potential_requirements: Array.from(reqSet),
    no_longer_applicable_requirements: Array.from(noLongerSet),
    missing_information_keys: missingInfoKeys,
    additional_evidence_keys: Array.from(evidenceSet),
    reusable_documents: reusableDocuments,
    unresolved_condition_keys: unresolvedKeys,
  };
}
