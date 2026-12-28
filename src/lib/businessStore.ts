"use client";

import { useSyncExternalStore } from "react";
import type { BusinessCategoryId } from "@/config/categories";
import {
  GENE_DEFINITIONS,
  type BusinessOperatingStatus,
  type BusinessProfileRecord,
  type GeneChangeRecord,
  type GeneVerificationStatus,
  type RegulatoryDnaSnapshot,
  type RegulatoryGene,
} from "@/config/regulatoryDna";
import { INITIAL_BUSINESS_PROFILES } from "@/config/sampleBusinessProfiles";

export interface BusinessStoreState {
  profiles: BusinessProfileRecord[];
  activeProfileId: string | null;
}

export interface StagedGeneEdit {
  gene_id: string;
  value: string | null;
  unit: string | null;
  source_reference: string | null;
  verification_status: GeneVerificationStatus;
  extracted_candidate_id?: string;
}

export interface CreateBusinessProfileInput {
  industry_category_id: BusinessCategoryId;
  operating_status: BusinessOperatingStatus;
  initialValues: Partial<Record<string, string>>;
}

const BUSINESS_STORAGE_KEY = "samvay.businessProfiles.v1";
const BUSINESS_CHANGE_EVENT = "samvay-business-profiles-change";

const DEFAULT_STORE_STATE: BusinessStoreState = {
  profiles: INITIAL_BUSINESS_PROFILES.map((p) => p),
  activeProfileId: INITIAL_BUSINESS_PROFILES[0]?.id ?? null,
};

let cachedRaw: string | null = null;
let cachedSnapshot: BusinessStoreState = DEFAULT_STORE_STATE;

function isValidStoreState(value: unknown): value is BusinessStoreState {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<BusinessStoreState>;
  return (
    Array.isArray(candidate.profiles) &&
    (candidate.activeProfileId === null ||
      typeof candidate.activeProfileId === "string")
  );
}

function readStateFromStorage(): BusinessStoreState {
  if (typeof window === "undefined") {
    return DEFAULT_STORE_STATE;
  }

  const raw = window.localStorage.getItem(BUSINESS_STORAGE_KEY);
  if (raw === null) {
    cachedRaw = null;
    cachedSnapshot = DEFAULT_STORE_STATE;
    return cachedSnapshot;
  }

  if (raw === cachedRaw) {
    return cachedSnapshot;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (isValidStoreState(parsed)) {
      cachedRaw = raw;
      cachedSnapshot = parsed;
      return cachedSnapshot;
    }
  } catch {
    // Fall back to default seeded state if stored JSON is malformed
  }

  cachedRaw = null;
  cachedSnapshot = DEFAULT_STORE_STATE;
  return cachedSnapshot;
}

function writeStateToStorage(nextState: BusinessStoreState): void {
  const serialized = JSON.stringify(nextState);
  cachedRaw = serialized;
  cachedSnapshot = nextState;
  window.localStorage.setItem(BUSINESS_STORAGE_KEY, serialized);
  window.dispatchEvent(new Event(BUSINESS_CHANGE_EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(BUSINESS_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(BUSINESS_CHANGE_EVENT, callback);
  };
}

function getServerSnapshot(): BusinessStoreState {
  return DEFAULT_STORE_STATE;
}

export function useBusinessStore(): BusinessStoreState {
  return useSyncExternalStore(
    subscribe,
    readStateFromStorage,
    getServerSnapshot
  );
}

export function setActiveBusinessProfile(profileId: string): void {
  const current = readStateFromStorage();
  if (!current.profiles.some((p) => p.id === profileId)) return;
  writeStateToStorage({
    ...current,
    activeProfileId: profileId,
  });
}

export function deleteBusinessProfile(profileId: string): void {
  const current = readStateFromStorage();
  const remaining = current.profiles.filter((p) => p.id !== profileId);
  const nextActive =
    current.activeProfileId === profileId
      ? remaining[0]?.id ?? null
      : current.activeProfileId;

  writeStateToStorage({
    profiles: remaining,
    activeProfileId: nextActive,
  });
}

export function createBusinessProfile(
  input: CreateBusinessProfileInput
): string {
  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();
  const profileId = `biz-${Date.now()}`;

  const genes: Record<string, RegulatoryGene> = {};
  const diff: GeneChangeRecord[] = [];

  for (const def of GENE_DEFINITIONS) {
    const rawVal = input.initialValues[def.gene_id]?.trim() ?? "";
    const hasValue = rawVal.length > 0;
    const status: GeneVerificationStatus = hasValue
      ? "user_reported"
      : "incomplete";

    const gene: RegulatoryGene = {
      gene_id: def.gene_id,
      category: def.category,
      field_key: def.field_key,
      value: hasValue ? rawVal : null,
      unit: def.default_unit,
      source_reference: hasValue ? "User Onboarding" : null,
      verification_status: status,
      last_updated: nowIso,
      version: 1,
    };

    genes[def.gene_id] = gene;

    if (hasValue) {
      diff.push({
        gene_id: def.gene_id,
        field_key: def.field_key,
        category: def.category,
        previous_value: null,
        new_value: rawVal,
        previous_unit: def.default_unit,
        new_unit: def.default_unit,
        previous_status: "incomplete",
        new_status: "user_reported",
      });
    }
  }

  const initialSnapshot: RegulatoryDnaSnapshot = {
    version: 1,
    created_at: nowIso,
    summary_key: "initialCreationSummary",
    diff,
    genes_snapshot: genes,
  };

  const newProfile: BusinessProfileRecord = {
    id: profileId,
    industry_category_id: input.industry_category_id,
    operating_status: input.operating_status,
    current_version: 1,
    created_at: nowIso,
    updated_at: nowIso,
    genes,
    snapshots: [initialSnapshot],
    extracted_candidates: [],
    consents: [
      {
        id: `consent-${profileId}-gst`,
        scope_key: "gstIdentityFinancial",
        purpose_key: "gstMediationPurpose",
        authorized_access_key: "gstAgentWorkspace",
        status: "active",
        expires_at: "2027-12-31",
        revoked_at: null,
      },
    ],
  };

  writeStateToStorage({
    profiles: [newProfile, ...current.profiles],
    activeProfileId: profileId,
  });

  return profileId;
}

export function commitGeneChanges(
  profileId: string,
  stagedEdits: readonly StagedGeneEdit[],
  customSummary: string
): void {
  if (stagedEdits.length === 0) return;

  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();

  const nextProfiles = current.profiles.map((profile) => {
    if (profile.id !== profileId) return profile;

    const nextGenes: Record<string, RegulatoryGene> = { ...profile.genes };
    const diff: GeneChangeRecord[] = [];
    const resolvedCandidateIds = new Set<string>();

    for (const edit of stagedEdits) {
      const existing = nextGenes[edit.gene_id];
      if (!existing) continue;

      const normalizedValue =
        edit.value !== null && edit.value.trim().length > 0
          ? edit.value.trim()
          : null;

      const nextStatus: GeneVerificationStatus =
        normalizedValue === null ? "incomplete" : edit.verification_status;

      const nextUnit =
        edit.unit !== null && edit.unit.trim().length > 0
          ? edit.unit.trim()
          : null;

      const nextSource =
        normalizedValue === null
          ? null
          : edit.source_reference && edit.source_reference.trim().length > 0
            ? edit.source_reference.trim()
            : existing.source_reference ?? "User Update";

      const updatedGene: RegulatoryGene = {
        ...existing,
        value: normalizedValue,
        unit: nextUnit,
        source_reference: nextSource,
        verification_status: nextStatus,
        last_updated: nowIso,
        version: existing.version + 1,
      };

      nextGenes[edit.gene_id] = updatedGene;

      diff.push({
        gene_id: existing.gene_id,
        field_key: existing.field_key,
        category: existing.category,
        previous_value: existing.value,
        new_value: updatedGene.value,
        previous_unit: existing.unit,
        new_unit: updatedGene.unit,
        previous_status: existing.verification_status,
        new_status: updatedGene.verification_status,
      });

      if (edit.extracted_candidate_id) {
        resolvedCandidateIds.add(edit.extracted_candidate_id);
      }
    }

    if (diff.length === 0) return profile;

    const nextVersion = profile.current_version + 1;
    const newSnapshot: RegulatoryDnaSnapshot = {
      version: nextVersion,
      created_at: nowIso,
      custom_summary: customSummary.trim() || undefined,
      summary_key: customSummary.trim() ? undefined : "manualUpdateSummary",
      diff,
      genes_snapshot: nextGenes,
    };

    return {
      ...profile,
      current_version: nextVersion,
      updated_at: nowIso,
      genes: nextGenes,
      snapshots: [newSnapshot, ...profile.snapshots],
      extracted_candidates: profile.extracted_candidates.filter(
        (candidate) => !resolvedCandidateIds.has(candidate.id)
      ),
    };
  });

  writeStateToStorage({
    ...current,
    profiles: nextProfiles,
  });
}

export function dismissExtractedCandidate(
  profileId: string,
  candidateId: string
): void {
  const current = readStateFromStorage();
  const nextProfiles = current.profiles.map((profile) => {
    if (profile.id !== profileId) return profile;
    return {
      ...profile,
      extracted_candidates: profile.extracted_candidates.filter(
        (c) => c.id !== candidateId
      ),
    };
  });

  writeStateToStorage({
    ...current,
    profiles: nextProfiles,
  });
}

export function revokeConsentGrant(profileId: string, consentId: string): void {
  const current = readStateFromStorage();
  const nowIso = new Date().toISOString();

  const nextProfiles = current.profiles.map((profile) => {
    if (profile.id !== profileId) return profile;
    return {
      ...profile,
      consents: profile.consents.map((consent) =>
        consent.id === consentId
          ? { ...consent, status: "revoked" as const, revoked_at: nowIso }
          : consent
      ),
    };
  });

  writeStateToStorage({
    ...current,
    profiles: nextProfiles,
  });
}

export function computeProfileCompletion(profile: BusinessProfileRecord): {
  populated: number;
  total: number;
  percentage: number;
} {
  const genesList = Object.values(profile.genes);
  const total = genesList.length;
  const populated = genesList.filter(
    (g) => g.value !== null && g.value.trim().length > 0
  ).length;
  const percentage = total > 0 ? Math.round((populated / total) * 100) : 0;
  return { populated, total, percentage };
}
