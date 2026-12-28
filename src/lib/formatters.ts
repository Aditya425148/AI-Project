export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  return `${(kb / 1024).toFixed(1)} MB`;
}

export function formatUtcDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toISOString().slice(0, 10);
}

export function formatUtcDateTime(iso: string | null): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${date.toISOString().slice(0, 10)} ${date.toISOString().slice(11, 16)} UTC`;
}

const UNIT_KEY_MAP: Record<string, string> = {
  "INR Lakhs": "units.inrLakhs",
  Employees: "units.employees",
  "Units / month": "units.unitsPerMonth",
  Documents: "units.documents",
};

export function formatUnitLabel(
  unit: string | null,
  tCommon: (key: string) => string
): string | null {
  if (!unit) return null;
  const key = UNIT_KEY_MAP[unit];
  return key ? tCommon(key) : unit;
}
