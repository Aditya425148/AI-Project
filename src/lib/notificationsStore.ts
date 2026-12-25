"use client";

import { useSyncExternalStore } from "react";
import {
  INITIAL_NOTIFICATIONS,
  type SystemNotificationRecord,
} from "@/config/activityLogs";

const NOTIFICATIONS_STORAGE_KEY = "samvay.notifications.v1";
const NOTIFICATIONS_CHANGE_EVENT = "samvay-notifications-change";

const DEFAULT_NOTIFICATIONS: SystemNotificationRecord[] =
  INITIAL_NOTIFICATIONS.map((n) => n);

let cachedRaw: string | null = null;
let cachedList: SystemNotificationRecord[] = DEFAULT_NOTIFICATIONS;

function isValidNotification(item: unknown): item is SystemNotificationRecord {
  if (!item || typeof item !== "object") return false;
  const c = item as Partial<SystemNotificationRecord>;
  return (
    typeof c.id === "string" &&
    typeof c.read === "boolean" &&
    typeof c.dismissed === "boolean" &&
    typeof c.target_href === "string"
  );
}

function readNotificationsFromStorage(): SystemNotificationRecord[] {
  if (typeof window === "undefined") {
    return DEFAULT_NOTIFICATIONS;
  }

  const raw = window.localStorage.getItem(NOTIFICATIONS_STORAGE_KEY);
  if (raw === null) {
    cachedRaw = null;
    cachedList = DEFAULT_NOTIFICATIONS;
    return cachedList;
  }

  if (raw === cachedRaw) {
    return cachedList;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed) && parsed.every(isValidNotification)) {
      cachedRaw = raw;
      cachedList = parsed;
      return cachedList;
    }
  } catch {
    // Fall back to defaults
  }

  cachedRaw = null;
  cachedList = DEFAULT_NOTIFICATIONS;
  return cachedList;
}

function writeNotificationsToStorage(items: SystemNotificationRecord[]): void {
  const serialized = JSON.stringify(items);
  cachedRaw = serialized;
  cachedList = items;
  window.localStorage.setItem(NOTIFICATIONS_STORAGE_KEY, serialized);
  window.dispatchEvent(new Event(NOTIFICATIONS_CHANGE_EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(NOTIFICATIONS_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(NOTIFICATIONS_CHANGE_EVENT, callback);
  };
}

function getServerSnapshot(): SystemNotificationRecord[] {
  return DEFAULT_NOTIFICATIONS;
}

export function useNotificationsStore(): SystemNotificationRecord[] {
  return useSyncExternalStore(
    subscribe,
    readNotificationsFromStorage,
    getServerSnapshot
  );
}

export function markNotificationRead(notificationId: string): void {
  const current = readNotificationsFromStorage();
  writeNotificationsToStorage(
    current.map((n) => (n.id === notificationId ? { ...n, read: true } : n))
  );
}

export function markAllNotificationsRead(): void {
  const current = readNotificationsFromStorage();
  writeNotificationsToStorage(current.map((n) => ({ ...n, read: true })));
}

export function dismissNotification(notificationId: string): void {
  const current = readNotificationsFromStorage();
  writeNotificationsToStorage(
    current.map((n) =>
      n.id === notificationId ? { ...n, dismissed: true, read: true } : n
    )
  );
}
