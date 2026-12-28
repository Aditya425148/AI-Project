"use client";

import { useSyncExternalStore } from "react";
import {
  DEFAULT_USER_ACCOUNT_STATE,
  type UserAccountState,
  type UserNotificationPreferences,
  type UserPersonalProfile,
  type UserPreferences,
  type UserSecurityPreferences,
} from "@/config/userProfile";

const USER_PROFILE_STORAGE_KEY = "samvay.userProfile.v1";
const USER_PROFILE_CHANGE_EVENT = "samvay-user-profile-change";

let cachedRaw: string | null = null;
let cachedState: UserAccountState = DEFAULT_USER_ACCOUNT_STATE;

function isValidState(value: unknown): value is UserAccountState {
  if (!value || typeof value !== "object") return false;
  const c = value as Partial<UserAccountState>;
  return Boolean(c.personal && c.preferences && c.notifications && c.security);
}

function readStateFromStorage(): UserAccountState {
  if (typeof window === "undefined") {
    return DEFAULT_USER_ACCOUNT_STATE;
  }

  const raw = window.localStorage.getItem(USER_PROFILE_STORAGE_KEY);
  if (raw === null) {
    cachedRaw = null;
    cachedState = DEFAULT_USER_ACCOUNT_STATE;
    return cachedState;
  }

  if (raw === cachedRaw) {
    return cachedState;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (isValidState(parsed)) {
      cachedRaw = raw;
      cachedState = parsed;
      return cachedState;
    }
  } catch {
    // Fall back to defaults
  }

  cachedRaw = null;
  cachedState = DEFAULT_USER_ACCOUNT_STATE;
  return cachedState;
}

function writeStateToStorage(nextState: UserAccountState): void {
  try {
    const serialized = JSON.stringify(nextState);
    window.localStorage.setItem(USER_PROFILE_STORAGE_KEY, serialized);
    cachedRaw = serialized;
    cachedState = nextState;
  } catch {
    const stripped: UserAccountState = {
      ...nextState,
      personal: {
        ...nextState.personal,
        avatar_data_url: null,
      },
    };
    try {
      const serialized = JSON.stringify(stripped);
      window.localStorage.setItem(USER_PROFILE_STORAGE_KEY, serialized);
      cachedRaw = serialized;
      cachedState = stripped;
    } catch {
      cachedState = nextState;
    }
  }

  window.dispatchEvent(new Event(USER_PROFILE_CHANGE_EVENT));
}

function subscribe(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(USER_PROFILE_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(USER_PROFILE_CHANGE_EVENT, callback);
  };
}

function getServerSnapshot(): UserAccountState {
  return DEFAULT_USER_ACCOUNT_STATE;
}

export function useUserProfileStore(): UserAccountState {
  return useSyncExternalStore(
    subscribe,
    readStateFromStorage,
    getServerSnapshot
  );
}

export function updatePersonalProfile(
  patch: Partial<UserPersonalProfile>
): void {
  const current = readStateFromStorage();
  writeStateToStorage({
    ...current,
    personal: {
      ...current.personal,
      ...patch,
    },
  });
}

export function updateUserPreferences(patch: Partial<UserPreferences>): void {
  const current = readStateFromStorage();
  writeStateToStorage({
    ...current,
    preferences: {
      ...current.preferences,
      ...patch,
    },
  });
}

export function updateNotificationPreferences(
  patch: Partial<UserNotificationPreferences>
): void {
  const current = readStateFromStorage();
  writeStateToStorage({
    ...current,
    notifications: {
      ...current.notifications,
      ...patch,
    },
  });
}

export function updateSecurityPreferences(
  patch: Partial<UserSecurityPreferences>
): void {
  const current = readStateFromStorage();
  writeStateToStorage({
    ...current,
    security: {
      ...current.security,
      ...patch,
    },
  });
}

export function getInitialsFromName(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "U";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}
