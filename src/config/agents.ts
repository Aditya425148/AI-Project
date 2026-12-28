export type AgentAvailability = "ready" | "preview" | "standby";

export type AgentId =
  | "gst-agent"
  | "msme-agent"
  | "food-safety-agent"
  | "municipal-agent"
  | "labour-agent"
  | "environment-agent";

export type AgentRegistryKey =
  | "gst"
  | "msme"
  | "foodSafety"
  | "municipal"
  | "labour"
  | "environment";

export type AgentActivityStatus =
  | "completed"
  | "inReview"
  | "drafted"
  | "scheduled";

export interface AgentActivityEntry {
  id: string;
  key: "task1" | "task2" | "task3";
  status: AgentActivityStatus;
}

export interface AgentMetadata {
  departmentCode: string;
  jurisdictionScope: "national" | "state" | "municipal";
  backendAdapterId: string;
  version: string;
}

export interface AgentConfig {
  id: AgentId;
  translationKey: AgentRegistryKey;
  availability: AgentAvailability;
  metadata: AgentMetadata;
  activities: readonly AgentActivityEntry[];
}

export const AGENT_REGISTRY: readonly AgentConfig[] = [
  {
    id: "gst-agent",
    translationKey: "gst",
    availability: "ready",
    metadata: {
      departmentCode: "GSTN-TAX",
      jurisdictionScope: "national",
      backendAdapterId: "adapter.gst.v1",
      version: "1.0-preview",
    },
    activities: [
      { id: "gst-act-1", key: "task1", status: "completed" },
      { id: "gst-act-2", key: "task2", status: "inReview" },
      { id: "gst-act-3", key: "task3", status: "drafted" },
    ],
  },
  {
    id: "msme-agent",
    translationKey: "msme",
    availability: "ready",
    metadata: {
      departmentCode: "MSME-UDYAM",
      jurisdictionScope: "national",
      backendAdapterId: "adapter.msme.v1",
      version: "1.0-preview",
    },
    activities: [
      { id: "msme-act-1", key: "task1", status: "completed" },
      { id: "msme-act-2", key: "task2", status: "inReview" },
      { id: "msme-act-3", key: "task3", status: "scheduled" },
    ],
  },
  {
    id: "food-safety-agent",
    translationKey: "foodSafety",
    availability: "preview",
    metadata: {
      departmentCode: "FSSAI-REG",
      jurisdictionScope: "national",
      backendAdapterId: "adapter.fssai.v1",
      version: "0.9-preview",
    },
    activities: [
      { id: "fssai-act-1", key: "task1", status: "inReview" },
      { id: "fssai-act-2", key: "task2", status: "drafted" },
      { id: "fssai-act-3", key: "task3", status: "completed" },
    ],
  },
  {
    id: "municipal-agent",
    translationKey: "municipal",
    availability: "ready",
    metadata: {
      departmentCode: "ULB-CIVIC",
      jurisdictionScope: "municipal",
      backendAdapterId: "adapter.municipal.v1",
      version: "1.0-preview",
    },
    activities: [
      { id: "muni-act-1", key: "task1", status: "completed" },
      { id: "muni-act-2", key: "task2", status: "scheduled" },
      { id: "muni-act-3", key: "task3", status: "drafted" },
    ],
  },
  {
    id: "labour-agent",
    translationKey: "labour",
    availability: "preview",
    metadata: {
      departmentCode: "LAB-EPFO",
      jurisdictionScope: "state",
      backendAdapterId: "adapter.labour.v1",
      version: "0.9-preview",
    },
    activities: [
      { id: "lab-act-1", key: "task1", status: "completed" },
      { id: "lab-act-2", key: "task2", status: "inReview" },
      { id: "lab-act-3", key: "task3", status: "scheduled" },
    ],
  },
  {
    id: "environment-agent",
    translationKey: "environment",
    availability: "standby",
    metadata: {
      departmentCode: "CPCB-SPCB",
      jurisdictionScope: "state",
      backendAdapterId: "adapter.environment.v1",
      version: "0.8-standby",
    },
    activities: [
      { id: "env-act-1", key: "task1", status: "drafted" },
      { id: "env-act-2", key: "task2", status: "inReview" },
      { id: "env-act-3", key: "task3", status: "completed" },
    ],
  },
] as const;

export function getAgentById(agentId: string): AgentConfig | undefined {
  return AGENT_REGISTRY.find((agent) => agent.id === agentId);
}
