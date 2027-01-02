export interface NavItemConfig {
  id: string;
  labelKey:
    | "home"
    | "myBusiness"
    | "agents"
    | "digitalTwin"
    | "documents";
  purposeKey: "home" | "myBusiness" | "agents" | "digitalTwin" | "documents";
  href: string;
  implemented: boolean;
}

export interface ProfileOptionConfig {
  id: string;
  labelKey:
    | "myProfile"
    | "businessProfile"
    | "accountSettings"
    | "signOut";
}

export const TOP_NAVIGATION_ITEMS: readonly NavItemConfig[] = [
  {
    id: "home",
    labelKey: "home",
    purposeKey: "home",
    href: "/",
    implemented: true,
  },
  {
    id: "my-business",
    labelKey: "myBusiness",
    purposeKey: "myBusiness",
    href: "/my-business",
    implemented: true,
  },
  {
    id: "agents",
    labelKey: "agents",
    purposeKey: "agents",
    href: "/agents",
    implemented: true,
  },
  {
    id: "digital-twin",
    labelKey: "digitalTwin",
    purposeKey: "digitalTwin",
    href: "/digital-twin",
    implemented: true,
  },
  {
    id: "documents",
    labelKey: "documents",
    purposeKey: "documents",
    href: "/documents",
    implemented: true,
  },
] as const;

export const PROFILE_MENU_OPTIONS: readonly ProfileOptionConfig[] = [
  { id: "my-profile", labelKey: "myProfile" },
  { id: "business-profile", labelKey: "businessProfile" },
  { id: "account-settings", labelKey: "accountSettings" },
  { id: "sign-out", labelKey: "signOut" },
] as const;
