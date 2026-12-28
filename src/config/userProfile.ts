import type { AppLocale } from "@/i18n/types";

export interface UserPersonalProfile {
  full_name: string | null;
  email: string;
  phone: string;
  avatar_data_url: string | null;
  created_at: string;
}

export interface UserPreferences {
  default_locale: AppLocale;
  voice_input_enabled: boolean;
  voice_auto_detect_language: boolean;
  accessibility_high_contrast: boolean;
  accessibility_reduced_motion: boolean;
  accessibility_large_text: boolean;
}

export interface UserNotificationPreferences {
  agent_updates: boolean;
  missing_documents: boolean;
  regulatory_updates: boolean;
  business_profile_changes: boolean;
  audit_reports: boolean;
  system_notifications: boolean;
}

export interface UserSecurityPreferences {
  two_factor_enabled: boolean;
  session_timeout_minutes: "30" | "60" | "240";
}

export interface MockActiveSession {
  id: string;
  device_key: "currentBrowser" | "officeDesktop";
  location: string;
  last_active: string;
  is_current: boolean;
}

export interface MockLoginActivity {
  id: string;
  timestamp: string;
  method_key: "passwordLocal" | "ssoPreview";
  location: string;
  status_key: "success" | "blockedPlaceholder";
}

export interface UserAccountState {
  personal: UserPersonalProfile;
  preferences: UserPreferences;
  notifications: UserNotificationPreferences;
  security: UserSecurityPreferences;
}

export const DEFAULT_USER_ACCOUNT_STATE: UserAccountState = {
  personal: {
    full_name: null,
    email: "aarav.kulkarni@sahyadrinaturals.example",
    phone: "+91 98200 41290",
    avatar_data_url: null,
    created_at: "2026-12-01T08:00:00.000Z",
  },
  preferences: {
    default_locale: "en",
    voice_input_enabled: true,
    voice_auto_detect_language: false,
    accessibility_high_contrast: false,
    accessibility_reduced_motion: true,
    accessibility_large_text: false,
  },
  notifications: {
    agent_updates: true,
    missing_documents: true,
    regulatory_updates: true,
    business_profile_changes: true,
    audit_reports: true,
    system_notifications: true,
  },
  security: {
    two_factor_enabled: true,
    session_timeout_minutes: "60",
  },
};

export const MOCK_ACTIVE_SESSIONS: readonly MockActiveSession[] = [
  {
    id: "sess-current",
    device_key: "currentBrowser",
    location: "Pune, IN",
    last_active: "2026-12-25T10:30:00.000Z",
    is_current: true,
  },
  {
    id: "sess-desktop",
    device_key: "officeDesktop",
    location: "Pune, IN",
    last_active: "2026-12-24T17:15:00.000Z",
    is_current: false,
  },
] as const;

export const MOCK_LOGIN_ACTIVITY: readonly MockLoginActivity[] = [
  {
    id: "log-01",
    timestamp: "2026-12-25T09:05:00.000Z",
    method_key: "passwordLocal",
    location: "Pune, IN",
    status_key: "success",
  },
  {
    id: "log-02",
    timestamp: "2026-12-23T14:20:00.000Z",
    method_key: "passwordLocal",
    location: "Pune, IN",
    status_key: "success",
  },
  {
    id: "log-03",
    timestamp: "2026-12-20T11:40:00.000Z",
    method_key: "ssoPreview",
    location: "Mumbai, IN",
    status_key: "blockedPlaceholder",
  },
] as const;
