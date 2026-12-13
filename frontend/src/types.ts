export const CATEGORIES = ["insult", "threat", "stalking", "unwanted_contact", "none"] as const;

export type Category = (typeof CATEGORIES)[number];

export type Recipient = "platform" | "school_work" | "police";

export type ExtractStatus = "ok" | "failed";

export type ReportStatus = "ok" | "fallback";

export interface ExtractMessage {
  timestamp_raw: string;
  sender: string;
  text: string;
  category: Category;
  severity: number;
}

export interface ExtractResponse {
  image_id: string;
  status: ExtractStatus;
  model: string | null;
  messages: ExtractMessage[];
  summary: string;
  error: string | null;
}

export interface TimelineEntryInput {
  key: string;
  image_id: string;
  image_index: number;
  message_index: number;
  account: string;
  linked_to: string;
  platform: string;
  timestamp_raw: string;
  timestamp_override: string | null;
  reference_date: string | null;
  sender: string;
  text: string;
  category: Category;
  severity: number;
  include: boolean;
}

export interface TimelineEntry extends TimelineEntryInput {
  log_id: string | null;
  timestamp_iso: string | null;
  timestamp_inferred: boolean;
  needs_review: boolean;
  duplicate_of: string | null;
  year_assumed: boolean;
}

export interface AccountSummary {
  account: string;
  platform: string;
  count: number;
  first: string | null;
  last: string | null;
  categories: Record<string, number>;
  max_severity: number;
  linked_to: string;
}

export interface TimelineRequest {
  default_year: number;
  entries: TimelineEntryInput[];
}

export interface TimelineResponse {
  entries: TimelineEntry[];
  accounts: AccountSummary[];
  total: number;
  duplicates_removed: number;
  needs_review: number;
}

export interface ReportRequest {
  recipient: Recipient;
  entries: TimelineEntry[];
  reporter_note: string;
  undated_confirmed: boolean;
}

export interface ReportResponse {
  recipient: Recipient;
  status: ReportStatus;
  model: string | null;
  title: string;
  summary: string;
  pattern: string;
  request: string;
  cited_ids_unknown: string[];
  attribution_warnings: string[];
}

export function asCategory(value: unknown): Category {
  if (value === "insult" || value === "threat" || value === "stalking" || value === "unwanted_contact" || value === "none") {
    return value;
  }
  return "none";
}

export function asSeverity(value: unknown): number {
  const number = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(number)) return 1;
  return Math.min(5, Math.max(1, Math.round(number)));
}

export function normaliseSender(sender: string): string {
  const value = sender.trim();
  if (!value) return "them";
  if (/^(me|user|you|self|owner)$/i.test(value)) return "me";
  return value;
}
