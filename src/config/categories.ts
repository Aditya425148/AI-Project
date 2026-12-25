export type BusinessCategoryId =
  | "food-and-beverage"
  | "retail-and-wholesale"
  | "manufacturing"
  | "agriculture"
  | "technology-and-it"
  | "healthcare"
  | "education"
  | "construction"
  | "transportation-and-logistics"
  | "professional-services"
  | "other";

export type BusinessCategoryKey =
  | "foodAndBeverage"
  | "retailAndWholesale"
  | "manufacturing"
  | "agriculture"
  | "technologyAndIt"
  | "healthcare"
  | "education"
  | "construction"
  | "transportationAndLogistics"
  | "professionalServices"
  | "other";

export interface BusinessCategoryConfig {
  id: BusinessCategoryId;
  translationKey: BusinessCategoryKey;
}

export const BUSINESS_CATEGORIES: readonly BusinessCategoryConfig[] = [
  { id: "food-and-beverage", translationKey: "foodAndBeverage" },
  { id: "retail-and-wholesale", translationKey: "retailAndWholesale" },
  { id: "manufacturing", translationKey: "manufacturing" },
  { id: "agriculture", translationKey: "agriculture" },
  { id: "technology-and-it", translationKey: "technologyAndIt" },
  { id: "healthcare", translationKey: "healthcare" },
  { id: "education", translationKey: "education" },
  { id: "construction", translationKey: "construction" },
  {
    id: "transportation-and-logistics",
    translationKey: "transportationAndLogistics",
  },
  { id: "professional-services", translationKey: "professionalServices" },
  { id: "other", translationKey: "other" },
] as const;
