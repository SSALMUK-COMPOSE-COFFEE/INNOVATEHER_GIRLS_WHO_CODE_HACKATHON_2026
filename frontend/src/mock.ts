import { MAX_IMAGE_BYTES, isAllowedImage } from "./files";
import { formatStamp } from "./format";
import { sha256Hex } from "./hash";
import type {
  AccountSummary,
  Category,
  ExtractMessage,
  ExtractResponse,
  ReportRequest,
  ReportResponse,
  TimelineEntry,
  TimelineEntryInput,
  TimelineRequest,
  TimelineResponse,
} from "./types";

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms);
  });
}

function line(
  timestampRaw: string,
  sender: string,
  text: string,
  category: Category,
  severity: number,
): ExtractMessage {
  return { timestamp_raw: timestampRaw, sender, text, category, severity };
}

const BLURRY: ExtractMessage[] = [
  line("", "them", "you think you can just ghost me after everything", "unwanted_contact", 2),
  line("Dec 2, 10:03 PM", "them", "fat ugly loser nobody even likes you", "insult", 3),
  line("", "them", "everyone at work is gonna see those pics", "threat", 4),
  line("", "me", "Delete them. I'm reporting you.", "none", 1),
  line("Dec 2, 10:06 PM", "them", "go ahead. see what happens to your car", "threat", 5),
];

const LONG_SCROLL: ExtractMessage[] = [
  line("Nov 20, 4:12 PM", "them", "hey! how was the exam?", "none", 1),
  line("", "me", "ok I think, thanks", "none", 1),
  line("", "them", "wanna grab coffee sometime?", "none", 1),
  line("", "me", "maybe, busy this week", "none", 1),
  line("Nov 21, 11:50 PM", "them", "?", "unwanted_contact", 2),
  line("", "them", "hello??", "unwanted_contact", 2),
  line("", "them", "you were online 5 min ago", "unwanted_contact", 3),
  line("Nov 22, 2:31 AM", "them", "so you're too good for me now", "unwanted_contact", 3),
  line("", "them", "whatever, slut", "insult", 3),
  line("", "me", "Please don't talk to me like that.", "none", 1),
  line("Nov 23, 8:05 AM", "them", "sorry I was drunk", "unwanted_contact", 2),
  line("", "them", "can we talk", "unwanted_contact", 2),
  line("", "them", "pls", "unwanted_contact", 2),
  line("Nov 23, 9:40 PM", "them", "I'm outside your dorm", "stalking", 4),
  line("", "them", "building C right? 3rd floor", "stalking", 4),
  line("", "them", "come down or I'm coming up", "threat", 5),
  line("", "me", "I'm calling campus security.", "none", 1),
  line("", "them", "lol they can't do anything", "unwanted_contact", 2),
  line("", "them", "I'll be waiting every night", "stalking", 4),
];

const DARK_DM: ExtractMessage[] = [
  line("Yesterday 9:14 PM", "them", "saw your story at the beach 🔥", "unwanted_contact", 2),
  line("", "them", "send more", "unwanted_contact", 3),
  line("", "them", "why'd you remove me from close friends", "unwanted_contact", 3),
  line("Today 12:02 AM", "them", "made 3 new accounts btw. blocking is pointless", "unwanted_contact", 4),
  line("", "them", "your mom works at the bakery on 5th right", "threat", 5),
  line("", "me", "Leave my family out of this.", "none", 1),
  line("", "them", "then answer me", "unwanted_contact", 3),
];

const EMOJI: ExtractMessage[] = [
  line("Dec 5, 7:30 PM", "them", "ratio + nobody asked 💀", "insult", 2),
  line("", "them", "kys fr", "threat", 5),
  line("", "them", "🔪🏠👀", "threat", 5),
  line("", "them", "ur address isnt that hard to find", "stalking", 4),
  line("", "them", "gonna pull up on u fr no cap", "threat", 5),
  line("", "me", "stop.", "none", 1),
  line("", "them", "watch ur back 🙂", "threat", 4),
];

const KOREAN: ExtractMessage[] = [
  line("2026년 12월 6일 오후 11:21", "them", "왜 답장 안 해", "unwanted_contact", 2),
  line("", "them", "너 오늘 강남역 2번 출구에서 봤다", "stalking", 4),
  line("", "them", "번호 바꿔도 소용없어 다 찾아낼 거야", "stalking", 4),
  line("", "me", "연락하지 마세요. 경찰에 신고할게요.", "none", 1),
  line("", "them", "신고해봐 ㅋㅋ 나오면 바로 찾아간다", "threat", 5),
  line("", "them", "진짜 죽여버린다", "threat", 5),
];

const BENIGN: ExtractMessage[] = [
  line("Dec 7, 8:00 PM", "them", "if you spoil the finale I will literally kill you 😂", "none", 1),
  line("", "me", "lmao my lips are sealed", "none", 1),
  line("", "them", "you're such an idiot I love you", "none", 1),
  line("", "them", "I know where you live so bring my hoodie back 😤", "none", 1),
  line("", "me", "tomorrow I promise", "none", 1),
];

const SAMPLES = [BLURRY, LONG_SCROLL, DARK_DM, EMOJI, KOREAN, BENIGN];

function sampleFor(file: File, hash: string): ExtractMessage[] | null {
  const name = file.name.toLowerCase();
  if (name.includes("fail") || name.includes("unreadable")) return null;
  if (name.includes("group")) {
    return [
      line("Dec 2, 8:01 PM", "xx.lucas.xx", "stop posting her number", "unwanted_contact", 3),
      line("", "jordan", "we know where she works", "threat", 4),
      line("", "me", "Do not contact me.", "none", 1),
    ];
  }
  if (name.includes("blur")) return BLURRY;
  if (name.includes("dan")) return LONG_SCROLL.map((message) => (message.sender === "them" ? { ...message, sender: "dan.p" } : { ...message }));
  if (name.includes("long")) return LONG_SCROLL;
  if (name.includes("lucas")) return DARK_DM.map((message) => (message.sender === "them" ? { ...message, sender: "xx.lucas.xx" } : { ...message }));
  if (name.includes("dark")) return DARK_DM;
  if (name.includes("emoji") || name.includes("slang") || name.includes("zxcv")) return EMOJI;
  if (name.includes("korean") || name.includes("kim")) return KOREAN;
  if (name.includes("benign") || name.includes("sarah")) return BENIGN;
  const index = Number.parseInt(hash.slice(0, 2), 16) % SAMPLES.length;
  return SAMPLES[index] ?? BLURRY;
}

export async function mockExtract(file: File): Promise<ExtractResponse> {
  await wait(450);
  if (file.size > MAX_IMAGE_BYTES) {
    throw new Error("This file is over 10 MB.");
  }
  if (!isAllowedImage(file)) {
    throw new Error("Only PNG, JPEG, and WebP images can be read.");
  }
  const imageId = await sha256Hex(file);
  const sample = sampleFor(file, imageId);
  if (!sample) {
    return {
      image_id: imageId,
      status: "failed",
      model: null,
      messages: [],
      summary: "",
      error: "The image could not be read.",
    };
  }
  return {
    image_id: imageId,
    status: "ok",
    model: "google/gemma-4-26b-a4b-it",
    messages: sample.map((message) => ({ ...message })),
    summary: "",
    error: null,
  };
}

const MONTHS: Record<string, number> = {
  jan: 1,
  january: 1,
  feb: 2,
  february: 2,
  mar: 3,
  march: 3,
  apr: 4,
  april: 4,
  may: 5,
  jun: 6,
  june: 6,
  jul: 7,
  july: 7,
  aug: 8,
  august: 8,
  sep: 9,
  sept: 9,
  september: 9,
  oct: 10,
  october: 10,
  nov: 11,
  november: 11,
  dec: 12,
  december: 12,
};

interface Stamp {
  y: number;
  m: number;
  d: number;
  h: number;
  min: number;
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function stampIso(stamp: Stamp): string {
  return `${stamp.y}-${pad(stamp.m)}-${pad(stamp.d)}T${pad(stamp.h)}:${pad(stamp.min)}`;
}

function validStamp(stamp: Stamp): boolean {
  if (stamp.m < 1 || stamp.m > 12 || stamp.d < 1 || stamp.h > 23 || stamp.min > 59) return false;
  const date = new Date(stamp.y, stamp.m - 1, stamp.d);
  return date.getFullYear() === stamp.y && date.getMonth() === stamp.m - 1 && date.getDate() === stamp.d;
}

function hour24(hour: number, marker: string | undefined): number | null {
  if (!marker) {
    if (hour < 0 || hour > 23) return null;
    return hour;
  }
  const token = marker.toLowerCase();
  const pm = token === "pm" || marker === "오후";
  const am = token === "am" || marker === "오전";
  if (!pm && !am) return null;
  if (hour < 1 || hour > 12) return null;
  if (am) return hour === 12 ? 0 : hour;
  return hour === 12 ? 12 : hour + 12;
}

function isRelative(raw: string): boolean {
  if (/어제|오늘|그제|내일|월요일|화요일|수요일|목요일|금요일|토요일|일요일/.test(raw)) return true;
  return /\b(yesterday|today|tomorrow|mon|tue|tues|wed|weds|thu|thur|thurs|fri|sat|sun|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b/i.test(
    raw,
  );
}

function parseFull(raw: string, year: number): Stamp | null {
  const iso = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::\d{2})?$/.exec(raw);
  if (iso) {
    const stamp = {
      y: Number(iso[1]),
      m: Number(iso[2]),
      d: Number(iso[3]),
      h: Number(iso[4]),
      min: Number(iso[5]),
    };
    return validStamp(stamp) ? stamp : null;
  }
  const korean =
    /^(?:(\d{4})\s*년\s*)?(\d{1,2})\s*월\s*(\d{1,2})\s*일(?:\s*(오전|오후))?\s*(\d{1,2})\s*:\s*(\d{2})\s*$/.exec(raw);
  if (korean) {
    const hour = hour24(Number(korean[5]), korean[4]);
    if (hour === null) return null;
    const stamp = {
      y: korean[1] ? Number(korean[1]) : year,
      m: Number(korean[2]),
      d: Number(korean[3]),
      h: hour,
      min: Number(korean[6]),
    };
    return validStamp(stamp) ? stamp : null;
  }
  const english =
    /^([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,)?\s*(?:(\d{4})(?:,)?\s+)?(\d{1,2}):(\d{2})\s*(am|pm)?$/i.exec(raw);
  if (english) {
    const month = MONTHS[english[1].toLowerCase()];
    if (!month) return null;
    const hour = hour24(Number(english[4]), english[6]);
    if (hour === null) return null;
    const stamp = {
      y: english[3] ? Number(english[3]) : year,
      m: month,
      d: Number(english[2]),
      h: hour,
      min: Number(english[5]),
    };
    return validStamp(stamp) ? stamp : null;
  }
  return null;
}

function parseTime(raw: string): { h: number; min: number } | null {
  const koreanClock = /^(오전|오후)\s*(\d{1,2})\s*시(?:\s*(\d{1,2})\s*분?)?\s*$/.exec(raw);
  if (koreanClock) {
    const hour = hour24(Number(koreanClock[2]), koreanClock[1]);
    if (hour === null) return null;
    const minute = koreanClock[3] ? Number(koreanClock[3]) : 0;
    if (minute > 59) return null;
    return { h: hour, min: minute };
  }
  const korean = /^(오전|오후)\s*(\d{1,2})\s*:\s*(\d{2})\s*$/.exec(raw);
  if (korean) {
    const hour = hour24(Number(korean[2]), korean[1]);
    if (hour === null) return null;
    const minute = Number(korean[3]);
    if (minute > 59) return null;
    return { h: hour, min: minute };
  }
  const english = /^(\d{1,2}):(\d{2})\s*(am|pm)?$/i.exec(raw);
  if (!english) return null;
  const hour = hour24(Number(english[1]), english[3]);
  if (hour === null) return null;
  const minute = Number(english[2]);
  if (minute > 59) return null;
  return { h: hour, min: minute };
}

function parseOverride(value: string | null): Stamp | null {
  if (!value) return null;
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(value.trim());
  if (!match) return null;
  const stamp = {
    y: Number(match[1]),
    m: Number(match[2]),
    d: Number(match[3]),
    h: Number(match[4]),
    min: Number(match[5]),
  };
  return validStamp(stamp) ? stamp : null;
}

interface Resolved {
  iso: string | null;
  inferred: boolean;
  needsReview: boolean;
  next: Stamp | null;
  yearAssumed: boolean;
  carry: boolean;
}

function rawHasYear(raw: string): boolean {
  if (/^\d{4}-\d{2}-\d{2}\b/.test(raw)) return true;
  if (/^\d{4}\s*년/.test(raw)) return true;
  return /\b(?:19|20)\d{2}\b/.test(raw);
}

interface Day {
  y: number;
  m: number;
  d: number;
}

const WEEKDAY_JS: Record<string, number> = {
  mon: 1,
  monday: 1,
  tue: 2,
  tues: 2,
  tuesday: 2,
  wed: 3,
  wednesday: 3,
  thu: 4,
  thur: 4,
  thurs: 4,
  thursday: 4,
  fri: 5,
  friday: 5,
  sat: 6,
  saturday: 6,
  sun: 0,
  sunday: 0,
  월요일: 1,
  화요일: 2,
  수요일: 3,
  목요일: 4,
  금요일: 5,
  토요일: 6,
  일요일: 0,
};

function parseReference(value: string | null): Day | null {
  if (!value) return null;
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value.trim());
  if (!match) return null;
  const day = { y: Number(match[1]), m: Number(match[2]), d: Number(match[3]) };
  const date = new Date(day.y, day.m - 1, day.d);
  if (date.getFullYear() !== day.y || date.getMonth() !== day.m - 1 || date.getDate() !== day.d) return null;
  return day;
}

function addDays(day: Day, delta: number): Day {
  const date = new Date(day.y, day.m - 1, day.d);
  date.setDate(date.getDate() + delta);
  return { y: date.getFullYear(), m: date.getMonth() + 1, d: date.getDate() };
}

function previousWeekday(anchor: Day, weekday: number): Day {
  const date = new Date(anchor.y, anchor.m - 1, anchor.d);
  let delta = (date.getDay() - weekday + 7) % 7;
  if (delta === 0) delta = 7;
  return addDays(anchor, -delta);
}

function relativeDay(token: string, anchor: Day): Day | null {
  if (token === "오늘") return anchor;
  if (token === "어제") return addDays(anchor, -1);
  const folded = token.toLowerCase();
  if (folded === "today") return anchor;
  if (folded === "yesterday") return addDays(anchor, -1);
  const weekday = WEEKDAY_JS[folded] ?? WEEKDAY_JS[token];
  if (weekday === undefined) return null;
  return previousWeekday(anchor, weekday);
}

function resolveRelative(raw: string, reference: string | null): Stamp | null {
  const anchor = parseReference(reference);
  if (!anchor) return null;
  const text = raw.trim();
  const english =
    /^(yesterday|today|monday|mon|tuesday|tues|tue|wednesday|wed|thursday|thurs|thur|thu|friday|fri|saturday|sat|sunday|sun)\.?\s*,?\s*(?:at\s+)?(.+)$/i.exec(
      text,
    );
  const korean = /^(어제|오늘|월요일|화요일|수요일|목요일|금요일|토요일|일요일)\s*,?\s*(.+)$/.exec(text);
  const match = english ?? korean;
  const token = match?.[1];
  const timeText = match?.[2]?.trim() ?? "";
  if (!token || !timeText) return null;
  const day = relativeDay(token, anchor);
  const time = parseTime(timeText);
  if (!day || !time) return null;
  return { ...day, h: time.h, min: time.min };
}

function resolveEntry(entry: TimelineEntryInput, year: number, prev: Stamp | null, carryIn: boolean): Resolved {
  if (entry.timestamp_override && entry.timestamp_override.trim()) {
    const override = parseOverride(entry.timestamp_override);
    if (!override) return { iso: null, inferred: false, needsReview: true, next: prev, yearAssumed: false, carry: carryIn };
    return { iso: stampIso(override), inferred: false, needsReview: false, next: override, yearAssumed: false, carry: false };
  }
  const raw = entry.timestamp_raw.trim();
  if (!raw) {
    if (!prev) return { iso: null, inferred: false, needsReview: true, next: prev, yearAssumed: false, carry: false };
    return { iso: stampIso(prev), inferred: true, needsReview: false, next: prev, yearAssumed: carryIn, carry: carryIn };
  }
  const relative = resolveRelative(raw, entry.reference_date);
  if (relative) return { iso: stampIso(relative), inferred: true, needsReview: false, next: relative, yearAssumed: false, carry: false };
  if (isRelative(raw)) return { iso: null, inferred: false, needsReview: true, next: prev, yearAssumed: false, carry: carryIn };
  const full = parseFull(raw, year);
  if (full) {
    const assumed = !rawHasYear(raw);
    return { iso: stampIso(full), inferred: false, needsReview: false, next: full, yearAssumed: assumed, carry: assumed };
  }
  const time = parseTime(raw);
  if (time) {
    if (!prev) return { iso: null, inferred: false, needsReview: true, next: prev, yearAssumed: false, carry: false };
    const next = { ...prev, h: time.h, min: time.min };
    return { iso: stampIso(next), inferred: true, needsReview: false, next, yearAssumed: carryIn, carry: carryIn };
  }
  return { iso: null, inferred: false, needsReview: true, next: prev, yearAssumed: false, carry: carryIn };
}

function norm(value: string): string {
  return value.normalize("NFC").replace(/\s+/g, " ").trim().toLowerCase();
}

function logId(index: number): string {
  return `R-${String(index).padStart(3, "0")}`;
}

function compareEntries(a: TimelineEntry, b: TimelineEntry): number {
  if (a.timestamp_iso === b.timestamp_iso) {
    if (a.image_index !== b.image_index) return a.image_index - b.image_index;
    return a.message_index - b.message_index;
  }
  if (a.timestamp_iso === null) return 1;
  if (b.timestamp_iso === null) return -1;
  return a.timestamp_iso < b.timestamp_iso ? -1 : 1;
}

export function buildTimeline(body: TimelineRequest): TimelineResponse {
  const groups = new Map<string, TimelineEntryInput[]>();
  for (const entry of body.entries) {
    const list = groups.get(entry.image_id);
    if (list) list.push(entry);
    else groups.set(entry.image_id, [entry]);
  }
  const resolved = new Map<string, Resolved>();
  for (const list of groups.values()) {
    list.sort((a, b) => a.message_index - b.message_index || a.image_index - b.image_index);
    let prev: Stamp | null = null;
    let carry = false;
    for (const entry of list) {
      const result = resolveEntry(entry, body.default_year, prev, carry);
      prev = result.next;
      carry = result.carry;
      resolved.set(entry.key, result);
    }
  }
  const prepared: TimelineEntry[] = body.entries.map((entry) => {
    const result = resolved.get(entry.key) ?? {
      iso: null,
      inferred: false,
      needsReview: true,
      next: null,
      yearAssumed: false,
      carry: false,
    };
    const reference = typeof entry.reference_date === "string" ? entry.reference_date.trim() : "";
    return {
      ...entry,
      linked_to: typeof entry.linked_to === "string" ? entry.linked_to : "",
      reference_date: reference || null,
      log_id: null,
      timestamp_iso: result.iso,
      timestamp_inferred: result.inferred,
      needs_review: result.needsReview,
      duplicate_of: null,
      year_assumed: result.yearAssumed,
    };
  });
  prepared.sort(compareEntries);
  const seen = new Map<string, string>();
  let sequence = 0;
  let duplicatesRemoved = 0;
  let needsReview = 0;
  for (const entry of prepared) {
    if (!entry.include) continue;
    if (entry.needs_review) needsReview += 1;
    const signature = [norm(entry.account), norm(entry.sender), norm(entry.text), entry.timestamp_iso ?? ""].join("\u0001");
    const kept = seen.get(signature);
    if (kept) {
      entry.duplicate_of = kept;
      duplicatesRemoved += 1;
      continue;
    }
    sequence += 1;
    const id = logId(sequence);
    entry.log_id = id;
    seen.set(signature, id);
  }
  const firstLink = new Map<string, string>();
  for (const entry of prepared) {
    const link = entry.linked_to.trim();
    if (link && !firstLink.has(entry.account)) firstLink.set(entry.account, link);
  }
  const buckets = new Map<string, AccountSummary>();
  for (const entry of prepared) {
    if (!entry.include || entry.duplicate_of || norm(entry.sender) === "me") continue;
    let bucket = buckets.get(entry.account);
    if (!bucket) {
      bucket = {
        account: entry.account,
        platform: entry.platform,
        count: 0,
        first: null,
        last: null,
        categories: {},
        max_severity: entry.severity,
        linked_to: firstLink.get(entry.account) ?? "",
      };
      buckets.set(entry.account, bucket);
    }
    bucket.count += 1;
    bucket.max_severity = Math.max(bucket.max_severity, entry.severity);
    bucket.categories[entry.category] = (bucket.categories[entry.category] ?? 0) + 1;
    if (entry.timestamp_iso) {
      if (!bucket.first || entry.timestamp_iso < bucket.first) bucket.first = entry.timestamp_iso;
      if (!bucket.last || entry.timestamp_iso > bucket.last) bucket.last = entry.timestamp_iso;
    }
  }
  const accounts = [...buckets.values()].sort((a, b) => b.count - a.count || a.account.localeCompare(b.account));
  const total = prepared.filter((entry) => entry.include && !entry.duplicate_of).length;
  return {
    entries: prepared,
    accounts,
    total,
    duplicates_removed: duplicatesRemoved,
    needs_review: needsReview,
  };
}

export async function mockTimeline(body: TimelineRequest): Promise<TimelineResponse> {
  await wait(120);
  return buildTimeline(body);
}

function includedRows(entries: TimelineEntry[]): TimelineEntry[] {
  return entries.filter((entry) => entry.include && !entry.duplicate_of && entry.log_id);
}

function listNames(values: string[]): string {
  if (values.length === 0) return "the account in this log";
  if (values.length === 1) return values[0] ?? "the account in this log";
  if (values.length === 2) return `${values[0]} and ${values[1]}`;
  return `${values.slice(0, -1).join(", ")}, and ${values[values.length - 1]}`;
}

function uniqueAccounts(rows: TimelineEntry[]): string[] {
  const found: string[] = [];
  for (const row of rows) {
    if (norm(row.sender) === "me") continue;
    if (!found.includes(row.account)) found.push(row.account);
  }
  return found;
}

function uniquePlatforms(rows: TimelineEntry[]): string[] {
  const found: string[] = [];
  for (const row of rows) {
    if (!found.includes(row.platform)) found.push(row.platform);
  }
  return found;
}

function dateRange(rows: TimelineEntry[]): string {
  const dates = rows.map((row) => row.timestamp_iso).filter((iso): iso is string => Boolean(iso)).sort();
  if (dates.length === 0) return "dates I still need to confirm";
  const first = formatStamp(dates[0] ?? null);
  const last = formatStamp(dates[dates.length - 1] ?? null);
  if (first === last) return first;
  return `${first} to ${last}`;
}

function categoryPhrase(rows: TimelineEntry[]): string {
  const labels: Record<Category, string> = {
    threat: "threats",
    stalking: "stalking",
    insult: "insults",
    unwanted_contact: "unwanted contact",
    none: "messages that were not flagged",
  };
  const counts = new Map<Category, number>();
  for (const row of rows) {
    if (norm(row.sender) === "me" || row.category === "none") continue;
    counts.set(row.category, (counts.get(row.category) ?? 0) + 1);
  }
  if (counts.size === 0) return "messages I want kept on the record";
  return [...counts.entries()].map(([category, count]) => `${labels[category]} (${count})`).join(", ");
}

function citeList(rows: TimelineEntry[]): string {
  const cites = rows.slice(0, 8).map((row) => `[${row.log_id}]`);
  if (rows.length > 8) cites.push("and the other lines in the evidence table");
  return cites.join(", ");
}

function mostSerious(rows: TimelineEntry[]): TimelineEntry {
  const fromThem = rows.filter((row) => norm(row.sender) !== "me");
  const pool = fromThem.length > 0 ? fromThem : rows;
  return pool.reduce((best, row) => (row.severity > best.severity ? row : best), pool[0] as TimelineEntry);
}

function unknownCites(text: string, known: Set<string>): string[] {
  const found = new Set<string>();
  for (const match of text.matchAll(/\[(R-\d+)\]/g)) {
    const id = match[1];
    if (id && !known.has(id)) found.add(id);
  }
  return [...found];
}

function attributionWarnings(rows: TimelineEntry[]): string[] {
  const accounts: string[] = [];
  for (const row of rows) {
    if (!accounts.includes(row.account)) accounts.push(row.account);
  }
  if (accounts.length < 2) return [];
  const linkOf = new Map<string, string>();
  for (const row of rows) {
    if (row.linked_to.trim() && !linkOf.has(row.account)) linkOf.set(row.account, row.linked_to.trim());
  }
  const warnings: string[] = [];
  if (accounts.every((account) => !linkOf.has(account))) {
    warnings.push("No link between these accounts has been confirmed.");
  }
  for (const account of accounts) {
    const link = linkOf.get(account);
    if (!link) continue;
    const label = account.trim() || "Account not confirmed";
    warnings.push(`${label} is filed on its own, and you identified it as the same person as ${link}.`);
  }
  return warnings;
}

function fallbackReport(body: ReportRequest, rows: TimelineEntry[]): ReportResponse {
  if (rows.length === 0) {
    return {
      recipient: body.recipient,
      status: "fallback",
      model: null,
      title: "Evidence report",
      summary: "No included messages were available, so this is only a placeholder.",
      pattern: "A pattern cannot be described without included messages.",
      request: "Please prepare this report again after at least one message is included.",
      cited_ids_unknown: [],
      attribution_warnings: [],
    };
  }
  const accounts = listNames(uniqueAccounts(rows));
  const range = dateRange(rows);
  const phrase = categoryPhrase(rows);
  const top = mostSerious(rows);
  const note = body.reporter_note.trim().slice(0, 1000);
  const summary = `This log has ${rows.length} included messages about ${accounts}, from ${range}. The highest severity line is "${top.text}" [${top.log_id}].${note ? ` Context I added: ${note}` : ""}`;
  return {
    recipient: body.recipient,
    status: "fallback",
    model: null,
    title: `Record of contact from ${accounts}`,
    summary,
    pattern: `The categories in the included lines are ${phrase}. Quoted from the log: "${top.text}" [${top.log_id}].`,
    request: "Please review the evidence table below together with my original screenshots.",
    cited_ids_unknown: [],
    attribution_warnings: attributionWarnings(rows),
  };
}

export function buildReport(body: ReportRequest): ReportResponse {
  const rows = includedRows(body.entries);
  const note = body.reporter_note.trim().slice(0, 1000);
  if (rows.length === 0) return fallbackReport(body, rows);
  const accounts = listNames(uniqueAccounts(rows));
  const platforms = listNames(uniquePlatforms(rows));
  const range = dateRange(rows);
  const phrase = categoryPhrase(rows);
  const cites = citeList(rows);
  const top = mostSerious(rows);
  const quote = `"${top.text}" [${top.log_id}]`;
  const context = note ? ` I also want to add this context: ${note}` : "";
  let title = "";
  let summary = "";
  let pattern = "";
  let request = "";
  if (body.recipient === "platform") {
    title = `Review request for ${accounts}`;
    summary = `I am asking you to review ${accounts} on ${platforms}. The messages I included run from ${range}. The most serious line in my log is ${quote}.${context}`;
    pattern = `The log shows ${phrase}. The lines I am asking you to look at include ${cites}.`;
    request = "Please review this account and remove the messages that are harassment, threats, or unwanted contact.";
  } else if (body.recipient === "school_work") {
    title = `Request for a meeting about contact from ${accounts}`;
    summary = `I am writing about contact from ${accounts} on ${platforms}. The messages I included run from ${range}. This is affecting how safe I feel while I study or work. The most serious line in my log is ${quote}.${context}`;
    pattern = `What repeats in the log is ${phrase}. I am relying on ${cites}.`;
    request =
      "I am asking for a meeting, and I would like to know what supportive or interim measures are available while this is reviewed.";
  } else {
    title = `Summary of contact from ${accounts}`;
    summary = `I am reporting contact from ${accounts} on ${platforms}. The included messages run from ${range}, in the order of the evidence table. I have kept the original screenshots. The most serious line is ${quote}.${context}`;
    pattern = `Across the log I see ${phrase}. Please read ${cites} with the quotes in the table.`;
    request =
      "I am asking for these messages to be noted as part of my report. I can show the original screenshots that the table was made from.";
  }
  const known = new Set(rows.map((row) => row.log_id).filter((id): id is string => Boolean(id)));
  return {
    recipient: body.recipient,
    status: "ok",
    model: "google/gemma-4-26b-a4b-it",
    title,
    summary,
    pattern,
    request,
    cited_ids_unknown: unknownCites(`${title}\n${summary}\n${pattern}\n${request}`, known),
    attribution_warnings: attributionWarnings(rows),
  };
}

export async function mockReport(body: ReportRequest): Promise<ReportResponse> {
  await wait(350);
  const undated = body.entries.some((entry) => entry.include && !entry.duplicate_of && !entry.timestamp_iso);
  if (undated && body.undated_confirmed !== true) {
    throw new Error("Some lines have no confirmed date.");
  }
  return buildReport(body);
}
