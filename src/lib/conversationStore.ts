"use client";

import { useSyncExternalStore } from "react";
import type { AgentId } from "@/config/agents";
import {
  INITIAL_CONVERSATIONS,
  getDateBucketForOffset,
  type ConversationDateBucket,
  type ConversationTranslationKey,
} from "@/config/conversations";

export interface ConversationDraftAttachment {
  name: string;
  sizeLabel: string;
}

export interface ConversationPromptEntry {
  id: string;
  prompt: string;
  attachments: ConversationDraftAttachment[];
  createdAtLabel: string;
}

export interface ConversationRecord {
  id: string;
  translationKey?: ConversationTranslationKey;
  customTitle?: string;
  agentId: AgentId;
  pinned: boolean;
  archived?: boolean;
  dayOffset: number;
  orderTimestamp: number;
  stagedEntries?: ConversationPromptEntry[];
}

const CONVERSATIONS_STORAGE_KEY = "samvay.conversations.v1";
const CONVERSATIONS_CHANGE_EVENT = "samvay-conversations-change";

const DEFAULT_RECORDS: ConversationRecord[] = INITIAL_CONVERSATIONS.map(
  (item) => ({
    id: item.id,
    translationKey: item.translationKey,
    agentId: item.agentId,
    pinned: item.pinned,
    dayOffset: item.dayOffset,
    orderTimestamp: item.orderTimestamp,
  })
).sort((a, b) => b.orderTimestamp - a.orderTimestamp);

let cachedRaw: string | null = null;
let cachedSnapshot: ConversationRecord[] = DEFAULT_RECORDS;

function sortChronologically(
  records: ConversationRecord[]
): ConversationRecord[] {
  return [...records].sort((a, b) => b.orderTimestamp - a.orderTimestamp);
}

function isValidRecord(item: unknown): item is ConversationRecord {
  if (!item || typeof item !== "object") return false;
  const candidate = item as Partial<ConversationRecord>;
  return (
    typeof candidate.id === "string" &&
    typeof candidate.agentId === "string" &&
    typeof candidate.pinned === "boolean" &&
    (candidate.archived === undefined || typeof candidate.archived === "boolean") &&
    typeof candidate.dayOffset === "number" &&
    typeof candidate.orderTimestamp === "number"
  );
}

function readRecordsFromStorage(): ConversationRecord[] {
  if (typeof window === "undefined") {
    return DEFAULT_RECORDS;
  }

  const raw = window.localStorage.getItem(CONVERSATIONS_STORAGE_KEY);
  if (raw === null) {
    cachedRaw = null;
    cachedSnapshot = DEFAULT_RECORDS;
    return cachedSnapshot;
  }

  if (raw === cachedRaw) {
    return cachedSnapshot;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.every(isValidRecord)) {
      cachedRaw = raw;
      cachedSnapshot = sortChronologically(parsed);
      return cachedSnapshot;
    }
  } catch {
    // Fall back to default seeded records if stored JSON is malformed
  }

  cachedRaw = null;
  cachedSnapshot = DEFAULT_RECORDS;
  return cachedSnapshot;
}

function writeRecordsToStorage(records: ConversationRecord[]): void {
  const sorted = sortChronologically(records);
  const serialized = JSON.stringify(sorted);
  cachedRaw = serialized;
  cachedSnapshot = sorted;
  window.localStorage.setItem(CONVERSATIONS_STORAGE_KEY, serialized);
  window.dispatchEvent(new Event(CONVERSATIONS_CHANGE_EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(CONVERSATIONS_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(CONVERSATIONS_CHANGE_EVENT, callback);
  };
}

function getServerSnapshot(): ConversationRecord[] {
  return DEFAULT_RECORDS;
}

export function useConversations(): ConversationRecord[] {
  return useSyncExternalStore(
    subscribe,
    readRecordsFromStorage,
    getServerSnapshot
  );
}

export function togglePinConversation(conversationId: string): void {
  const current = readRecordsFromStorage();
  const next = current.map((conv) =>
    conv.id === conversationId ? { ...conv, pinned: !conv.pinned } : conv
  );
  writeRecordsToStorage(next);
}

export function renameConversation(
  conversationId: string,
  nextTitle: string
): void {
  const trimmed = nextTitle.trim();
  if (!trimmed) return;

  const current = readRecordsFromStorage();
  const next = current.map((conv) =>
    conv.id === conversationId ? { ...conv, customTitle: trimmed } : conv
  );
  writeRecordsToStorage(next);
}

export function deleteConversation(conversationId: string): void {
  const current = readRecordsFromStorage();
  const next = current.filter((conv) => conv.id !== conversationId);
  writeRecordsToStorage(next);
}

export function archiveConversation(conversationId: string): void {
  const current = readRecordsFromStorage();
  const next = current.map((conv) =>
    conv.id === conversationId
      ? { ...conv, archived: true, pinned: false }
      : conv
  );
  writeRecordsToStorage(next);
}

export function unarchiveConversation(conversationId: string): void {
  const current = readRecordsFromStorage();
  const next = current.map((conv) =>
    conv.id === conversationId ? { ...conv, archived: false } : conv
  );
  writeRecordsToStorage(next);
}

export function addStagedPromptToAgent(
  agentId: AgentId,
  conversationId: string | null,
  prompt: string,
  attachments: ConversationDraftAttachment[]
): string {
  const current = readRecordsFromStorage();
  const nowMs = Date.now();
  const entry: ConversationPromptEntry = {
    id: `entry-${nowMs}`,
    prompt,
    attachments,
    createdAtLabel: new Date(nowMs).toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    }),
  };

  if (conversationId) {
    const exists = current.some((c) => c.id === conversationId);
    if (exists) {
      const next = current.map((conv) =>
        conv.id === conversationId
          ? {
              ...conv,
              dayOffset: 0,
              orderTimestamp: nowMs,
              stagedEntries: [...(conv.stagedEntries ?? []), entry],
            }
          : conv
      );
      writeRecordsToStorage(next);
      return conversationId;
    }
  }

  const newId = `conv-${agentId}-${nowMs}`;
  const titleSnippet =
    prompt.length > 56 ? `${prompt.slice(0, 56).trim()}...` : prompt;

  const created: ConversationRecord = {
    id: newId,
    customTitle: titleSnippet || attachments[0]?.name || agentId,
    agentId,
    pinned: false,
    dayOffset: 0,
    orderTimestamp: nowMs,
    stagedEntries: [entry],
  };

  writeRecordsToStorage([created, ...current]);
  return newId;
}

export function getConversationDateGroup(
  record: ConversationRecord
): ConversationDateBucket {
  return getDateBucketForOffset(record.dayOffset);
}
