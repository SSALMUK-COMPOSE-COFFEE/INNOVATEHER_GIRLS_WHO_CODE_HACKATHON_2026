import type { TimelineEntry, TimelineEntryInput, TimelineRequest, TimelineResponse } from "../types";
import { normaliseSender } from "../types";
import { filedAccount, linkFor, type AccountLink } from "./accounts";
import type { ImageItem, MessageDraft } from "./types";

export function blankMessage(): MessageDraft {
  return {
    timestampRaw: "",
    timestampOverride: null,
    sender: "them",
    text: "",
    category: "none",
    severity: 1,
    include: true,
  };
}

export function canBuildLog(images: ImageItem[]): boolean {
  return images.some((image) => {
    if (image.status === "reading") return false;
    if (image.kind === "file" && image.status === "done") return true;
    return image.messages.some((message) => message.text.trim().length > 0);
  });
}

export function buildTimelineRequest(images: ImageItem[], links: AccountLink[]): TimelineRequest {
  const entries: TimelineEntryInput[] = [];
  for (const image of images) {
    if (image.status === "reading") continue;
    image.messages.forEach((message, index) => {
      if (!message.text.trim()) return;
      const account = filedAccount(image, message.sender);
      const platform = image.platform.trim() || "Chat app";
      entries.push({
        key: `${image.imageId}:${index}`,
        image_id: image.imageId,
        image_index: image.order,
        message_index: index,
        account,
        linked_to: linkFor(account, links),
        platform,
        timestamp_raw: message.timestampRaw,
        timestamp_override: message.timestampOverride,
        reference_date: image.referenceDate.trim() || null,
        sender: normaliseSender(message.sender),
        text: message.text,
        category: message.category,
        severity: message.severity,
        include: message.include,
      });
    });
  }
  return {
    default_year: new Date().getFullYear(),
    entries,
  };
}

export function timelineSignature(images: ImageItem[], links: AccountLink[]): string {
  return JSON.stringify(buildTimelineRequest(images, links));
}

export interface AccountGroup {
  account: string;
  platform: string;
  entries: TimelineEntry[];
}

export function groupByAccount(timeline: TimelineResponse): AccountGroup[] {
  const groups = new Map<string, TimelineEntry[]>();
  for (const entry of timeline.entries) {
    const list = groups.get(entry.account);
    if (list) list.push(entry);
    else groups.set(entry.account, [entry]);
  }
  const ordered: AccountGroup[] = [];
  const seen = new Set<string>();
  for (const account of timeline.accounts) {
    if (seen.has(account.account)) continue;
    seen.add(account.account);
    const entries = groups.get(account.account);
    if (!entries || entries.length === 0) continue;
    ordered.push({ account: account.account, platform: account.platform, entries });
  }
  for (const [account, entries] of groups) {
    if (seen.has(account) || entries.length === 0) continue;
    ordered.push({ account, platform: entries[0]?.platform ?? "", entries });
  }
  return ordered;
}

export function reportRows(entries: TimelineEntry[]): TimelineEntry[] {
  return entries.filter((entry) => entry.include && !entry.duplicate_of && entry.log_id);
}

export function findImage(images: ImageItem[], imageId: string, imageIndex: number | null): ImageItem | undefined {
  if (imageIndex !== null) {
    const exact = images.find((image) => image.imageId === imageId && image.order === imageIndex);
    if (exact) return exact;
  }
  return images.find((image) => image.imageId === imageId);
}

export function filledCount(image: ImageItem): number {
  return image.messages.filter((message) => message.text.trim().length > 0).length;
}
