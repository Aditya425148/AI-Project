import type { AgentId } from "./agents";

export type ConversationTranslationKey =
  | "gstInputCredit"
  | "udyamRenewal"
  | "fssaiLabeling"
  | "tradeLicense"
  | "epfChallan"
  | "pcbConsent"
  | "eWayBill"
  | "msmeSamadhaan"
  | "shopAct"
  | "waterDischarge";

export type ConversationDateBucket =
  | "today"
  | "yesterday"
  | "previous7Days"
  | "older";

export interface ConversationConfig {
  id: string;
  translationKey: ConversationTranslationKey;
  agentId: AgentId;
  pinned: boolean;
  dayOffset: number;
  orderTimestamp: number;
}

export const MAX_RECENT_UNPINNED_CONVERSATIONS = 5;

const SEED_BASE_MS = 1_766_650_000_000;
const DAY_MS = 86_400_000;
const HOUR_MS = 3_600_000;

export const INITIAL_CONVERSATIONS: readonly ConversationConfig[] = [
  {
    id: "conv-gst-itc",
    translationKey: "gstInputCredit",
    agentId: "gst-agent",
    pinned: true,
    dayOffset: 0,
    orderTimestamp: SEED_BASE_MS - 2 * HOUR_MS,
  },
  {
    id: "conv-fssai-labeling",
    translationKey: "fssaiLabeling",
    agentId: "food-safety-agent",
    pinned: false,
    dayOffset: 0,
    orderTimestamp: SEED_BASE_MS - 4 * HOUR_MS,
  },
  {
    id: "conv-udyam-renewal",
    translationKey: "udyamRenewal",
    agentId: "msme-agent",
    pinned: true,
    dayOffset: 1,
    orderTimestamp: SEED_BASE_MS - 1 * DAY_MS - 2 * HOUR_MS,
  },
  {
    id: "conv-trade-license",
    translationKey: "tradeLicense",
    agentId: "municipal-agent",
    pinned: false,
    dayOffset: 1,
    orderTimestamp: SEED_BASE_MS - 1 * DAY_MS - 5 * HOUR_MS,
  },
  {
    id: "conv-epf-challan",
    translationKey: "epfChallan",
    agentId: "labour-agent",
    pinned: false,
    dayOffset: 3,
    orderTimestamp: SEED_BASE_MS - 3 * DAY_MS,
  },
  {
    id: "conv-pcb-consent",
    translationKey: "pcbConsent",
    agentId: "environment-agent",
    pinned: false,
    dayOffset: 5,
    orderTimestamp: SEED_BASE_MS - 5 * DAY_MS,
  },
  {
    id: "conv-eway-bill",
    translationKey: "eWayBill",
    agentId: "gst-agent",
    pinned: false,
    dayOffset: 6,
    orderTimestamp: SEED_BASE_MS - 6 * DAY_MS,
  },
  {
    id: "conv-msme-samadhaan",
    translationKey: "msmeSamadhaan",
    agentId: "msme-agent",
    pinned: false,
    dayOffset: 12,
    orderTimestamp: SEED_BASE_MS - 12 * DAY_MS,
  },
  {
    id: "conv-shop-act",
    translationKey: "shopAct",
    agentId: "labour-agent",
    pinned: false,
    dayOffset: 19,
    orderTimestamp: SEED_BASE_MS - 19 * DAY_MS,
  },
  {
    id: "conv-water-discharge",
    translationKey: "waterDischarge",
    agentId: "environment-agent",
    pinned: false,
    dayOffset: 30,
    orderTimestamp: SEED_BASE_MS - 30 * DAY_MS,
  },
] as const;

export function getDateBucketForOffset(
  dayOffset: number
): ConversationDateBucket {
  if (dayOffset <= 0) return "today";
  if (dayOffset === 1) return "yesterday";
  if (dayOffset <= 7) return "previous7Days";
  return "older";
}
