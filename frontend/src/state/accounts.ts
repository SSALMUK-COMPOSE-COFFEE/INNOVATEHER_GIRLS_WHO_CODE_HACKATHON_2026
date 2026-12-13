import { plural, formatStamp } from "../format";
import { normaliseSender, type TimelineEntry, type TimelineResponse } from "../types";
import type { AccountChoice, ImageItem } from "./types";

export interface AccountLink {
  account: string;
  linkedTo: string;
}

export interface AccountProblem {
  localId: string;
  fileName: string;
  text: string;
}

export interface PrintAccount {
  account: string;
  count: number;
  range: string;
  linkedTo: string;
}

export interface ReportGateState {
  problems: AccountProblem[];
  undatedKeys: string[];
  undatedOk: boolean;
  ready: boolean;
}

export const UNCONFIRMED_TEXT =
  "No account name was read from this screenshot. Look at it and choose who this conversation is with.";
export const MANUAL_ACCOUNT_TEXT = "Add the account name for the messages you entered by hand.";
export const CONFIRM_NAME_TEXT = "Confirm this account name before it is used in the log.";

export function accountKey(name: string): string {
  return name.trim().replace(/^@/, "").trim().toLowerCase();
}

export function namesEqual(a: string, b: string): boolean {
  const left = accountKey(a);
  const right = accountKey(b);
  return left.length > 0 && left === right;
}

export function sameAccount(a: string, b: string): boolean {
  if (!a.trim() && !b.trim()) return true;
  return namesEqual(a, b);
}

export function isSelfOrUnknown(sender: string): boolean {
  const normalised = normaliseSender(sender).toLowerCase();
  return normalised === "me" || normalised === "them";
}

export function readNamesFrom(messages: { sender: string }[]): string[] {
  const names: string[] = [];
  const seen = new Set<string>();
  for (const message of messages) {
    const label = message.sender.trim();
    if (!label || isSelfOrUnknown(label)) continue;
    const key = accountKey(label);
    if (!key || seen.has(key)) continue;
    seen.add(key);
    names.push(label);
  }
  return names;
}

export function quoteList(names: string[]): string {
  const quoted = names.map((name) => `"${name}"`);
  if (quoted.length <= 1) return quoted[0] ?? "";
  if (quoted.length === 2) return `${quoted[0]} and ${quoted[1]}`;
  return `${quoted.slice(0, -1).join(", ")}, and ${quoted[quoted.length - 1]}`;
}

export function conflictText(typed: string, shown: string): string {
  return `You typed "${typed}", but this screenshot shows "${shown}". Whose messages are these?`;
}

export function groupConflictText(typed: string, names: string[]): string {
  return `You typed "${typed}", but this screenshot shows ${quoteList(names)}. Whose messages are these?`;
}

export function groupNote(names: string[]): string {
  const first = names[0] ?? "";
  return `This screenshot shows more than one sender (${names.join(", ")}). Each line is filed under the person who sent it. Lines from you are filed under "${first}".`;
}

export function samePersonLine(linkedTo: string): string {
  return `You confirmed this is the same person as ${linkedTo}`;
}

export function accountHeading(account: string): string {
  return account.trim() ? account : "Account not confirmed";
}

export function fromLabel(entry: { sender: string; account: string }): string {
  const account = entry.account.trim();
  if (normaliseSender(entry.sender).toLowerCase() === "me") {
    return account ? `Me (to ${account})` : "Me";
  }
  return account || "Account not confirmed";
}

export function isGroupImage(image: ImageItem): boolean {
  return image.readNames.length >= 2;
}

export function hasIncludedContent(image: ImageItem): boolean {
  return image.status !== "reading" && image.messages.some((message) => message.include && message.text.trim().length > 0);
}

function senderAccount(image: ImageItem, sender: string): string {
  if (isSelfOrUnknown(sender)) return image.readNames[0] ?? "";
  return sender.trim() || image.readNames[0] || "";
}

export function filedAccount(image: ImageItem, sender: string): string {
  if (image.kind === "manual") return image.account.trim();
  if (image.readNames.length >= 2) return senderAccount(image, sender);
  if (image.readNames.length === 1) {
    const read = image.readNames[0] ?? "";
    if (!image.accountConfirmed) return read;
    return image.account.trim() || read;
  }
  if (!image.accountConfirmed) return "";
  return image.account.trim();
}

export function blockingText(image: ImageItem): string | null {
  if (image.status === "reading") return null;
  if (image.kind === "manual") return image.account.trim() ? null : MANUAL_ACCOUNT_TEXT;
  if (image.readNames.length >= 2) {
    const typed = image.typedAccount.trim();
    const mismatch = Boolean(typed) && !image.readNames.some((name) => namesEqual(name, typed));
    if (mismatch && !image.accountConfirmed) return groupConflictText(typed, image.readNames);
    return null;
  }
  if (image.readNames.length === 1) {
    const read = image.readNames[0] ?? "";
    const typed = image.typedAccount.trim();
    if (!image.accountConfirmed && typed && !namesEqual(typed, read)) return conflictText(typed, read);
    if (!image.accountConfirmed && !namesEqual(image.account, read)) return CONFIRM_NAME_TEXT;
    return null;
  }
  if (!image.accountConfirmed || !image.account.trim()) return UNCONFIRMED_TEXT;
  return null;
}

export function accountProblems(images: ImageItem[]): AccountProblem[] {
  const problems: AccountProblem[] = [];
  for (const image of images) {
    if (!hasIncludedContent(image)) continue;
    const text = blockingText(image);
    if (!text) continue;
    problems.push({ localId: image.localId, fileName: image.fileName, text });
  }
  return problems;
}

export function decisionText(image: ImageItem): string {
  if (image.accountChoice === "shown") return `Filed under "${image.account}" (as shown).`;
  if (image.accountChoice === "misread") return `Filed under "${image.account}" (you said the AI misread the name).`;
  if (image.accountChoice === "linked" && image.linkedTo.trim()) {
    return `Filed under "${image.account}". You confirmed this is the same person as ${image.linkedTo.trim()}.`;
  }
  if (image.accountChoice === "linked") return `Filed under "${image.account}" (as shown).`;
  if (image.accountChoice === "group") return "Names kept as shown.";
  if (image.accountChoice === "typed" || image.accountChoice === "confirmed") return `Confirmed as "${image.account}".`;
  return "";
}

export function settleAccount(
  image: ImageItem,
  messages: { sender: string }[],
): Pick<ImageItem, "readNames" | "account" | "linkedTo" | "accountConfirmed" | "accountChoice"> {
  const readNames = readNamesFrom(messages);
  const typed = image.typedAccount.trim();
  if (readNames.length === 1) {
    const shown = readNames[0] ?? "";
    if (!typed || namesEqual(typed, shown)) {
      return { readNames, account: shown, linkedTo: "", accountConfirmed: true, accountChoice: "" };
    }
    return { readNames, account: shown, linkedTo: "", accountConfirmed: false, accountChoice: "" };
  }
  if (readNames.length > 1) {
    const mismatch = Boolean(typed) && !readNames.some((name) => namesEqual(name, typed));
    return {
      readNames,
      account: readNames[0] ?? "",
      linkedTo: "",
      accountConfirmed: !mismatch,
      accountChoice: "",
    };
  }
  return {
    readNames,
    account: "",
    linkedTo: "",
    accountConfirmed: false,
    accountChoice: "",
  };
}

export function applyAccountDraft(image: ImageItem, account: string): ImageItem {
  if (account === image.account) return image;
  if (image.kind === "manual") {
    return { ...image, account, accountConfirmed: account.trim().length > 0, accountChoice: "" };
  }
  if (image.readNames.length === 0) {
    return { ...image, account, accountConfirmed: false, accountChoice: "", linkedTo: "" };
  }
  if (image.readNames.length > 1) return { ...image, account };
  const read = image.readNames[0] ?? "";
  if (namesEqual(account, read)) {
    const typed = image.typedAccount.trim();
    const conflict = Boolean(typed) && !namesEqual(typed, read);
    return {
      ...image,
      account,
      accountConfirmed: !conflict,
      accountChoice: "",
      linkedTo: image.linkedTo,
    };
  }
  return { ...image, account, accountConfirmed: false, accountChoice: "", linkedTo: "" };
}

export function resolveAccount(image: ImageItem, choice: Exclude<AccountChoice, "">): ImageItem {
  if (choice === "shown" && image.readNames[0]) {
    return { ...image, account: image.readNames[0], linkedTo: "", accountConfirmed: true, accountChoice: "shown" };
  }
  if (choice === "misread" && image.typedAccount.trim()) {
    return { ...image, account: image.typedAccount.trim(), linkedTo: "", accountConfirmed: true, accountChoice: "misread" };
  }
  if (choice === "linked" && image.readNames[0] && image.typedAccount.trim()) {
    return {
      ...image,
      account: image.readNames[0],
      linkedTo: image.typedAccount.trim(),
      accountConfirmed: true,
      accountChoice: "linked",
    };
  }
  if (choice === "group") return { ...image, accountConfirmed: true, accountChoice: "group" };
  if (choice === "typed" && image.readNames.length === 0 && image.typedAccount.trim()) {
    return { ...image, account: image.typedAccount.trim(), linkedTo: "", accountConfirmed: true, accountChoice: "typed" };
  }
  if (choice === "confirmed" && image.account.trim()) {
    return { ...image, account: image.account.trim(), linkedTo: "", accountConfirmed: true, accountChoice: "confirmed" };
  }
  return image;
}

export function resetAccountChoice(image: ImageItem): ImageItem {
  if (image.readNames.length >= 2) {
    const typed = image.typedAccount.trim();
    const mismatch = Boolean(typed) && !image.readNames.some((name) => namesEqual(name, typed));
    return { ...image, accountConfirmed: !mismatch, accountChoice: "", linkedTo: "" };
  }
  if (image.readNames.length === 1) {
    const read = image.readNames[0] ?? "";
    const typed = image.typedAccount.trim();
    const conflict = Boolean(typed) && !namesEqual(typed, read);
    return { ...image, account: read, linkedTo: "", accountConfirmed: !conflict, accountChoice: "" };
  }
  return { ...image, account: "", accountConfirmed: false, accountChoice: "", linkedTo: "" };
}

export function upsertLink(links: AccountLink[], account: string, linkedTo: string): AccountLink[] {
  const rest = links.filter((item) => !sameAccount(item.account, account));
  if (!linkedTo.trim()) return rest;
  return [...rest, { account, linkedTo: linkedTo.trim() }];
}

export function linkFor(account: string, links: AccountLink[]): string {
  const found = links.find((item) => sameAccount(item.account, account) && item.linkedTo.trim() && !sameAccount(item.linkedTo, account));
  return found?.linkedTo.trim() ?? "";
}

export function sameKeys(left: string[], right: string[]): boolean {
  if (left.length !== right.length) return false;
  for (let index = 0; index < left.length; index += 1) {
    if (left[index] !== right[index]) return false;
  }
  return true;
}

export function undatedKeys(entries: TimelineEntry[]): string[] {
  return entries
    .filter((entry) => entry.include && entry.needs_review)
    .map((entry) => entry.key)
    .sort();
}

export function reportGate(state: {
  images: ImageItem[];
  timeline: TimelineResponse | null;
  undatedAckKeys: string[] | null;
}): ReportGateState {
  const problems = accountProblems(state.images);
  const keys = state.timeline ? undatedKeys(state.timeline.entries) : [];
  const undatedOk = keys.length === 0 || (state.undatedAckKeys !== null && sameKeys(state.undatedAckKeys, keys));
  return {
    problems,
    undatedKeys: keys,
    undatedOk,
    ready: state.timeline !== null && problems.length === 0 && undatedOk,
  };
}

function rangeText(rows: TimelineEntry[]): string {
  const dates = rows
    .map((row) => row.timestamp_iso)
    .filter((iso): iso is string => Boolean(iso))
    .sort();
  if (dates.length === 0) return "Date not confirmed";
  const first = formatStamp(dates[0] ?? null);
  const last = formatStamp(dates[dates.length - 1] ?? null);
  return first === last ? first : `${first} to ${last}`;
}

export function printAccounts(rows: TimelineEntry[]): PrintAccount[] {
  const order: string[] = [];
  const groups = new Map<string, TimelineEntry[]>();
  for (const row of rows) {
    const list = groups.get(row.account);
    if (list) list.push(row);
    else {
      groups.set(row.account, [row]);
      order.push(row.account);
    }
  }
  return order.map((account) => {
    const all = groups.get(account) ?? [];
    const list = all.filter((row) => normaliseSender(row.sender).toLowerCase() !== "me");
    const linkedTo = all.find((row) => row.linked_to.trim())?.linked_to.trim() ?? "";
    return {
      account: accountHeading(account),
      count: list.length,
      range: rangeText(list),
      linkedTo,
    };
  });
}

export function printAccountLine(item: PrintAccount): string {
  const base = `${item.account}: ${plural(item.count, "message from this account", "messages from this account")}${item.count > 0 ? `, ${item.range}` : ""}`;
  if (!item.linkedTo) return base;
  return `${base}; identified by the reporter as the same person as ${item.linkedTo}`;
}

export function noAccountLink(list: PrintAccount[]): boolean {
  return list.length > 1 && list.every((item) => !item.linkedTo.trim());
}
