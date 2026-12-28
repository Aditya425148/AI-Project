import type { DigitalTwinScenario } from "@/config/digitalTwin";

type TranslatorFn = (key: string) => string;

export function getScenarioDisplay(
  scenario: DigitalTwinScenario,
  tTwin: TranslatorFn
): { title: string; description: string } {
  const title = scenario.custom_title
    ? scenario.custom_title
    : scenario.title_key
      ? tTwin(`scenarios.seeded.${scenario.title_key}`)
      : scenario.id;

  const description = scenario.custom_description
    ? scenario.custom_description
    : scenario.description_key
      ? tTwin(`scenarios.seeded.${scenario.description_key}`)
      : "";

  return { title, description };
}
