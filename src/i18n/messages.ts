import type { AppLocale } from "./types";

import enCommon from "./dictionaries/en/common.json";
import enNavigation from "./dictionaries/en/navigation.json";
import enSidebar from "./dictionaries/en/sidebar.json";
import enHome from "./dictionaries/en/home.json";
import enCategories from "./dictionaries/en/categories.json";
import enAgents from "./dictionaries/en/agents.json";
import enHistory from "./dictionaries/en/history.json";
import enMyBusiness from "./dictionaries/en/myBusiness.json";
import enDigitalTwin from "./dictionaries/en/digitalTwin.json";
import enDocuments from "./dictionaries/en/documents.json";
import enCompliance from "./dictionaries/en/compliance.json";
import enActivity from "./dictionaries/en/activity.json";
import enProfile from "./dictionaries/en/profile.json";

import hiCommon from "./dictionaries/hi/common.json";
import hiNavigation from "./dictionaries/hi/navigation.json";
import hiSidebar from "./dictionaries/hi/sidebar.json";
import hiHome from "./dictionaries/hi/home.json";
import hiCategories from "./dictionaries/hi/categories.json";
import hiAgents from "./dictionaries/hi/agents.json";
import hiHistory from "./dictionaries/hi/history.json";
import hiMyBusiness from "./dictionaries/hi/myBusiness.json";
import hiDigitalTwin from "./dictionaries/hi/digitalTwin.json";
import hiDocuments from "./dictionaries/hi/documents.json";
import hiCompliance from "./dictionaries/hi/compliance.json";
import hiActivity from "./dictionaries/hi/activity.json";
import hiProfile from "./dictionaries/hi/profile.json";

export const messagesByLocale = {
  en: {
    common: enCommon,
    navigation: enNavigation,
    sidebar: enSidebar,
    home: enHome,
    categories: enCategories,
    agents: enAgents,
    history: enHistory,
    myBusiness: enMyBusiness,
    digitalTwin: enDigitalTwin,
    documents: enDocuments,
    compliance: enCompliance,
    activity: enActivity,
    profile: enProfile,
  },
  hi: {
    common: hiCommon,
    navigation: hiNavigation,
    sidebar: hiSidebar,
    home: hiHome,
    categories: hiCategories,
    agents: hiAgents,
    history: hiHistory,
    myBusiness: hiMyBusiness,
    digitalTwin: hiDigitalTwin,
    documents: hiDocuments,
    compliance: hiCompliance,
    activity: hiActivity,
    profile: hiProfile,
  },
} as const;

export type AppMessages = (typeof messagesByLocale)[AppLocale];
