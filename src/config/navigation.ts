export interface NavItemConfig {
  id: string;
  labelKey:
    | "home"
    | "myBusiness"
    | "agents"
    | "digitalTwin"
    | "documents"
    | "compliance"
    | "activity";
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
    href: "/",
    implemented: true,
  },
  {
    id: "my-business",
    labelKey: "myBusiness",
    href: "/my-business",
    implemented: true,
  },
  {
    id: "agents",
    labelKey: "agents",
    href: "/agents",
    implemented: true,
  },
  {
    id: "digital-twin",
    labelKey: "digitalTwin",
    href: "/digital-twin",
    implemented: true,
  },
  {
    id: "documents",
    labelKey: "documents",
    href: "/documents",
    implemented: true,
  },
  {
    id: "compliance",
    labelKey: "compliance",
    href: "/compliance",
    implemented: true,
  },
  {
    id: "activity",
    labelKey: "activity",
    href: "/activity",
    implemented: true,
  },
] as const;

export const PROFILE_MENU_OPTIONS: readonly ProfileOptionConfig[] = [
  { id: "my-profile", labelKey: "myProfile" },
  { id: "business-profile", labelKey: "businessProfile" },
  { id: "account-settings", labelKey: "accountSettings" },
  { id: "sign-out", labelKey: "signOut" },
] as const;
