import { mockExtract, mockReport, mockTimeline } from "./mock";
import {
  asCategory,
  asSeverity,
  type ExtractResponse,
  type ReportRequest,
  type ReportResponse,
  type TimelineRequest,
  type TimelineResponse,
} from "./types";

function mockEnabled(): boolean {
  return import.meta.env.VITE_MOCK === "1";
}

async function errorText(response: Response): Promise<string> {
  if (response.status === 413) return "This file is over 10 MB.";
  if (response.status === 415) return "Only PNG, JPEG, and WebP images can be read.";
  try {
    const data: unknown = await response.json();
    if (data && typeof data === "object" && "detail" in data) {
      const detail = (data as { detail: unknown }).detail;
      if (typeof detail === "string" && detail.trim()) return detail;
    }
  } catch {
    return "The server could not complete that request.";
  }
  return "The server could not complete that request.";
}

export function sanitizeExtract(data: ExtractResponse): ExtractResponse {
  return {
    image_id: String(data.image_id ?? ""),
    status: data.status === "failed" ? "failed" : "ok",
    model: typeof data.model === "string" ? data.model : null,
    summary: typeof data.summary === "string" ? data.summary : "",
    error: typeof data.error === "string" ? data.error : null,
    messages: Array.isArray(data.messages)
      ? data.messages.map((message) => ({
          timestamp_raw: String(message.timestamp_raw ?? ""),
          sender: String(message.sender ?? "them"),
          text: String(message.text ?? ""),
          category: asCategory(message.category),
          severity: asSeverity(message.severity),
        }))
      : [],
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object";
}

function sanitizeTimeline(data: unknown): TimelineResponse {
  const record = isRecord(data) ? data : {};
  const entries = Array.isArray(record.entries) ? record.entries : [];
  const accounts = Array.isArray(record.accounts) ? record.accounts : [];
  return {
    total: typeof record.total === "number" ? record.total : 0,
    duplicates_removed: typeof record.duplicates_removed === "number" ? record.duplicates_removed : 0,
    needs_review: typeof record.needs_review === "number" ? record.needs_review : 0,
    entries: entries.filter(isRecord).map((entry) => ({
      key: String(entry.key ?? ""),
      image_id: String(entry.image_id ?? ""),
      image_index: Number(entry.image_index ?? 0),
      message_index: Number(entry.message_index ?? 0),
      account: String(entry.account ?? ""),
      linked_to: typeof entry.linked_to === "string" ? entry.linked_to : "",
      platform: String(entry.platform ?? ""),
      timestamp_raw: String(entry.timestamp_raw ?? ""),
      timestamp_override: typeof entry.timestamp_override === "string" ? entry.timestamp_override : null,
      reference_date: typeof entry.reference_date === "string" && entry.reference_date.trim() ? entry.reference_date.trim() : null,
      sender: String(entry.sender ?? ""),
      text: String(entry.text ?? ""),
      category: asCategory(entry.category),
      severity: asSeverity(entry.severity),
      include: entry.include !== false,
      log_id: typeof entry.log_id === "string" && entry.log_id ? entry.log_id : null,
      timestamp_iso: typeof entry.timestamp_iso === "string" ? entry.timestamp_iso : null,
      timestamp_inferred: Boolean(entry.timestamp_inferred),
      needs_review: Boolean(entry.needs_review),
      duplicate_of: typeof entry.duplicate_of === "string" ? entry.duplicate_of : null,
      year_assumed: entry.year_assumed === true,
    })),
    accounts: accounts.filter(isRecord).map((account) => ({
      account: String(account.account ?? ""),
      platform: String(account.platform ?? ""),
      count: Number(account.count ?? 0),
      first: typeof account.first === "string" ? account.first : null,
      last: typeof account.last === "string" ? account.last : null,
      categories: isRecord(account.categories)
        ? Object.fromEntries(
            Object.entries(account.categories).filter((entry): entry is [string, number] => typeof entry[1] === "number"),
          )
        : {},
      max_severity: asSeverity(account.max_severity),
      linked_to: typeof account.linked_to === "string" ? account.linked_to : "",
    })),
  };
}

function sanitizeReport(data: unknown, fallbackRecipient: ReportRequest["recipient"]): ReportResponse {
  const record = isRecord(data) ? data : {};
  const recipient =
    record.recipient === "platform" || record.recipient === "school_work" || record.recipient === "police"
      ? record.recipient
      : fallbackRecipient;
  const unknown = Array.isArray(record.cited_ids_unknown)
    ? record.cited_ids_unknown.filter((item): item is string => typeof item === "string")
    : [];
  const warnings = Array.isArray(record.attribution_warnings)
    ? record.attribution_warnings.filter((item): item is string => typeof item === "string" && item.trim().length > 0)
    : [];
  return {
    recipient,
    status: record.status === "fallback" ? "fallback" : "ok",
    model: typeof record.model === "string" ? record.model : null,
    title: String(record.title ?? ""),
    summary: String(record.summary ?? ""),
    pattern: String(record.pattern ?? ""),
    request: String(record.request ?? ""),
    cited_ids_unknown: unknown,
    attribution_warnings: warnings,
  };
}

async function postJson(path: string, body: unknown): Promise<unknown> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  if (!response.ok) throw new Error(await errorText(response));
  return response.json() as Promise<unknown>;
}

export async function extractImage(file: File): Promise<ExtractResponse> {
  if (mockEnabled()) return mockExtract(file);
  const body = new FormData();
  body.append("file", file);
  const response = await fetch("/api/extract", { method: "POST", body, cache: "no-store" });
  if (!response.ok) throw new Error(await errorText(response));
  const data: unknown = await response.json();
  if (!isRecord(data) || !Array.isArray(data.messages) || typeof data.image_id !== "string") {
    throw new Error("The server returned an unexpected response.");
  }
  return sanitizeExtract(data as unknown as ExtractResponse);
}

export async function postTimeline(body: TimelineRequest): Promise<TimelineResponse> {
  if (mockEnabled()) return mockTimeline(body);
  return sanitizeTimeline(await postJson("/api/timeline", body));
}

export async function postReport(body: ReportRequest): Promise<ReportResponse> {
  if (mockEnabled()) return mockReport(body);
  const payload = {
    recipient: body.recipient,
    entries: body.entries,
    reporter_note: body.reporter_note.slice(0, 1000),
    undated_confirmed: body.undated_confirmed === true,
  };
  return sanitizeReport(await postJson("/api/report", payload), body.recipient);
}
