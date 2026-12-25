"use client";

import { useSyncExternalStore } from "react";
import {
  createBaselineProposedChanges,
  runSimulatedEvaluation,
  type DigitalTwinScenario,
  type ScenarioProposedChanges,
} from "@/config/digitalTwin";
import type { BusinessProfileRecord } from "@/config/regulatoryDna";
import { INITIAL_BUSINESS_PROFILES } from "@/config/sampleBusinessProfiles";

const SCENARIOS_STORAGE_KEY = "samvay.digitalTwinScenarios.v1";
const SCENARIOS_CHANGE_EVENT = "samvay-digital-twin-scenarios-change";

function buildDefaultScenarios(): DigitalTwinScenario[] {
  const seedProfile = INITIAL_BUSINESS_PROFILES[0];
  if (!seedProfile) return [];

  const baseChanges = createBaselineProposedChanges(seedProfile);

  const expansionChanges: ScenarioProposedChanges = {
    ...baseChanges,
    annual_turnover: "68.0",
    investment: "28.0",
    premises_mode: "home_to_commercial",
    location_premises:
      "Plot 22, Chakan MIDC Phase II, Pune, Maharashtra 410501",
    employee_count: "26",
  };

  const secondFacilityChanges: ScenarioProposedChanges = {
    ...baseChanges,
    annual_turnover: "84.0",
    investment: "45.0",
    production_capacity: "24000",
    premises_mode: "add_location",
    additional_locations_count: 1,
    employee_count: "32",
    business_activities:
      "Cold-pressed edible oil extraction, retail packaging, and regional warehousing",
  };

  const t1 = "2026-12-21T10:20:00.000Z";
  const t2 = "2026-12-24T11:45:00.000Z";

  return [
    {
      id: "scen-commercial-expansion",
      profile_id: seedProfile.id,
      baseline_version: seedProfile.current_version,
      title_key: "commercialExpansion",
      description_key: "commercialExpansionDesc",
      proposed_changes: expansionChanges,
      created_at: t1,
      updated_at: t1,
      status: "evaluated",
      evaluation: runSimulatedEvaluation(seedProfile, expansionChanges, t1),
    },
    {
      id: "scen-second-facility",
      profile_id: seedProfile.id,
      baseline_version: seedProfile.current_version,
      title_key: "secondFacility",
      description_key: "secondFacilityDesc",
      proposed_changes: secondFacilityChanges,
      created_at: t2,
      updated_at: t2,
      status: "evaluated",
      evaluation: runSimulatedEvaluation(seedProfile, secondFacilityChanges, t2),
    },
  ];
}

const DEFAULT_SCENARIOS: DigitalTwinScenario[] = buildDefaultScenarios();

let cachedRaw: string | null = null;
let cachedScenarios: DigitalTwinScenario[] = DEFAULT_SCENARIOS;

function isValidScenario(item: unknown): item is DigitalTwinScenario {
  if (!item || typeof item !== "object") return false;
  const c = item as Partial<DigitalTwinScenario>;
  return (
    typeof c.id === "string" &&
    typeof c.profile_id === "string" &&
    typeof c.baseline_version === "number" &&
    Boolean(c.proposed_changes)
  );
}

function sortScenarios(
  items: DigitalTwinScenario[]
): DigitalTwinScenario[] {
  return [...items].sort((a, b) =>
    b.updated_at.localeCompare(a.updated_at)
  );
}

function readScenariosFromStorage(): DigitalTwinScenario[] {
  if (typeof window === "undefined") {
    return DEFAULT_SCENARIOS;
  }

  const raw = window.localStorage.getItem(SCENARIOS_STORAGE_KEY);
  if (raw === null) {
    cachedRaw = null;
    cachedScenarios = DEFAULT_SCENARIOS;
    return cachedScenarios;
  }

  if (raw === cachedRaw) {
    return cachedScenarios;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.every(isValidScenario)) {
      cachedRaw = raw;
      cachedScenarios = sortScenarios(parsed);
      return cachedScenarios;
    }
  } catch {
    // Fall back to default seeded scenarios
  }

  cachedRaw = null;
  cachedScenarios = DEFAULT_SCENARIOS;
  return cachedScenarios;
}

function writeScenariosToStorage(items: DigitalTwinScenario[]): void {
  const sorted = sortScenarios(items);
  const serialized = JSON.stringify(sorted);
  cachedRaw = serialized;
  cachedScenarios = sorted;
  window.localStorage.setItem(SCENARIOS_STORAGE_KEY, serialized);
  window.dispatchEvent(new Event(SCENARIOS_CHANGE_EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(SCENARIOS_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SCENARIOS_CHANGE_EVENT, callback);
  };
}

function getServerSnapshot(): DigitalTwinScenario[] {
  return DEFAULT_SCENARIOS;
}

export function useAllDigitalTwinScenarios(): DigitalTwinScenario[] {
  return useSyncExternalStore(
    subscribe,
    readScenariosFromStorage,
    getServerSnapshot
  );
}

export function createDigitalTwinScenario(
  profile: BusinessProfileRecord,
  input: {
    title: string;
    description: string;
    proposedChanges: ScenarioProposedChanges;
    evaluateNow: boolean;
  }
): string {
  const current = readScenariosFromStorage();
  const nowIso = new Date().toISOString();
  const id = `scen-${Date.now()}`;

  const created: DigitalTwinScenario = {
    id,
    profile_id: profile.id,
    baseline_version: profile.current_version,
    custom_title: input.title.trim(),
    custom_description: input.description.trim(),
    proposed_changes: input.proposedChanges,
    created_at: nowIso,
    updated_at: nowIso,
    status: input.evaluateNow ? "evaluated" : "draft",
    evaluation: input.evaluateNow
      ? runSimulatedEvaluation(profile, input.proposedChanges, nowIso)
      : null,
  };

  writeScenariosToStorage([created, ...current]);
  return id;
}

export function updateDigitalTwinScenario(
  profile: BusinessProfileRecord,
  scenarioId: string,
  input: {
    title?: string;
    description: string;
    proposedChanges: ScenarioProposedChanges;
    evaluateNow: boolean;
  }
): void {
  const current = readScenariosFromStorage();
  const nowIso = new Date().toISOString();

  const next = current.map((scen) => {
    if (scen.id !== scenarioId) return scen;

    return {
      ...scen,
      baseline_version: profile.current_version,
      custom_title:
        input.title !== undefined && input.title.trim().length > 0
          ? input.title.trim()
          : scen.custom_title,
      custom_description: input.description.trim(),
      description_key:
        input.description.trim().length > 0 ? undefined : scen.description_key,
      proposed_changes: input.proposedChanges,
      updated_at: nowIso,
      status: input.evaluateNow ? ("evaluated" as const) : ("draft" as const),
      evaluation: input.evaluateNow
        ? runSimulatedEvaluation(profile, input.proposedChanges, nowIso)
        : null,
    };
  });

  writeScenariosToStorage(next);
}

export function renameDigitalTwinScenario(
  scenarioId: string,
  nextTitle: string
): void {
  const trimmed = nextTitle.trim();
  if (!trimmed) return;

  const current = readScenariosFromStorage();
  const nowIso = new Date().toISOString();

  const next = current.map((scen) =>
    scen.id === scenarioId
      ? {
          ...scen,
          custom_title: trimmed,
          title_key: undefined,
          updated_at: nowIso,
        }
      : scen
  );

  writeScenariosToStorage(next);
}

export function duplicateDigitalTwinScenario(
  scenarioId: string,
  resolvedOriginalTitle: string,
  copyLabel: string
): string | null {
  const current = readScenariosFromStorage();
  const source = current.find((s) => s.id === scenarioId);
  if (!source) return null;

  const nowIso = new Date().toISOString();
  const newId = `scen-${Date.now()}`;

  const clone: DigitalTwinScenario = {
    ...source,
    id: newId,
    title_key: undefined,
    custom_title: `${resolvedOriginalTitle} (${copyLabel})`,
    created_at: nowIso,
    updated_at: nowIso,
  };

  writeScenariosToStorage([clone, ...current]);
  return newId;
}

export function deleteDigitalTwinScenario(scenarioId: string): void {
  const current = readScenariosFromStorage();
  writeScenariosToStorage(current.filter((s) => s.id !== scenarioId));
}
