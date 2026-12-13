export function overrideValue(value: string): string | null {
  const match = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})/.exec(value);
  return match?.[1] ?? null;
}

export function completeDate(value: string): boolean {
  const match = /^(\d{4})-\d{2}-\d{2}(?:T\d{2}:\d{2}.*)?$/.exec(value);
  return match !== null && Number(match[1]) >= 2000;
}

export function formatStamp(iso: string | null): string {
  if (!iso) return "Date needed";
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso);
  if (!match) return iso;
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]), Number(match[4]), Number(match[5]));
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function formatGenerated(date: Date): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "long",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

const RELATIVE_STAMP =
  /\b(?:yesterday|today|tomorrow|monday|mon|tuesday|tues|tue|wednesday|wed|thursday|thurs|thur|thu|friday|fri|saturday|sat|sunday|sun)\b|어제|오늘|내일|그저께|내일모레|그제|모레|월요일|화요일|수요일|목요일|금요일|토요일|일요일/i;

export function relativeStamp(raw: string): boolean {
  return RELATIVE_STAMP.test(raw);
}

export function plural(count: number, singular: string, pluralLabel: string): string {
  return `${count} ${count === 1 ? singular : pluralLabel}`;
}

export function showRawStamp(entry: { timestamp_raw: string; needs_review: boolean }): boolean {
  if (!entry.timestamp_raw.trim()) return false;
  return relativeStamp(entry.timestamp_raw) || Boolean(entry.needs_review);
}

export function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const match = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})/.exec(iso);
  return match?.[1] ?? "";
}

export function assumedYear(entries: { include: boolean; year_assumed: boolean; timestamp_iso: string | null }[]): number {
  for (const entry of entries) {
    if (!entry.include || !entry.year_assumed || !entry.timestamp_iso) continue;
    const year = Number(entry.timestamp_iso.slice(0, 4));
    if (Number.isInteger(year) && year > 0) return year;
  }
  return new Date().getFullYear();
}

export function anyYearAssumed(entries: { include: boolean; year_assumed: boolean }[]): boolean {
  return entries.some((entry) => entry.include && entry.year_assumed);
}

export function yearAssumptionNote(year: number): string {
  return `Some screenshots do not show a year, so ${year} was assumed.`;
}
