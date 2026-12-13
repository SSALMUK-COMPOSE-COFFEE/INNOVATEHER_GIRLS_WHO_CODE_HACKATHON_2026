import type { Category, ExtractResponse, Recipient, ReportStatus, TimelineResponse } from "../types";

export type Step = 1 | 2 | 3;

export type AccountChoice = "" | "shown" | "misread" | "linked" | "typed" | "confirmed" | "group";

export interface MessageDraft {
  timestampRaw: string;
  timestampOverride: string | null;
  sender: string;
  text: string;
  category: Category;
  severity: number;
  include: boolean;
}

export interface ImageItem {
  localId: string;
  imageId: string;
  contentHash: string | null;
  order: number;
  fileName: string;
  previewUrl: string | null;
  platform: string;
  account: string;
  typedAccount: string;
  readNames: string[];
  linkedTo: string;
  accountConfirmed: boolean;
  accountChoice: AccountChoice;
  referenceDate: string;
  status: "reading" | "done" | "failed";
  model: string | null;
  error: string | null;
  messages: MessageDraft[];
  manualOpen: boolean;
  kind: "file" | "manual";
  sample?: boolean;
}

export interface Notice {
  id: string;
  text: string;
}

export interface SavedReport {
  recipient: Recipient;
  status: ReportStatus;
  model: string | null;
  title: string;
  summary: string;
  pattern: string;
  request: string;
  citedIdsUnknown: string[];
  attributionWarnings: string[];
  source: string;
}

export interface State {
  step: Step;
  consent: boolean;
  platformDraft: string;
  accountDraft: string;
  referenceDateDraft: string;
  images: ImageItem[];
  notices: Notice[];
  timeline: TimelineResponse | null;
  timelineLoading: boolean;
  timelineRefreshing: boolean;
  timelinePending: boolean;
  timelineError: string | null;
  accountLinks: { account: string; linkedTo: string }[];
  undatedAckKeys: string[] | null;
  hideContent: boolean;
  verifyKey: string | null;
  reporterNote: string;
  recipient: Recipient;
  reports: Partial<Record<Recipient, SavedReport>>;
  reportLoading: boolean;
  reportError: string | null;
  attachAppendix: boolean;
}

export type ReportField = "title" | "summary" | "pattern" | "request";

export type Action =
  | { type: "set-consent"; value: boolean }
  | { type: "set-platform-draft"; value: string }
  | { type: "set-account-draft"; value: string }
  | { type: "set-reference-draft"; value: string }
  | { type: "notice"; notice: Notice }
  | { type: "clear-notices" }
  | { type: "add-image"; image: ImageItem }
  | { type: "remove-image"; localId: string }
  | { type: "extract-finished"; localId: string; result: ExtractResponse }
  | { type: "extract-failed"; localId: string; error: string }
  | { type: "patch-image"; localId: string; account?: string; platform?: string; referenceDate?: string; manualOpen?: boolean }
  | { type: "add-message"; localId: string }
  | { type: "remove-message"; localId: string; index: number }
  | { type: "patch-message"; localId: string; index: number; patch: Partial<MessageDraft> }
  | { type: "set-step"; step: Step }
  | { type: "timeline-loading" }
  | { type: "timeline-success"; timeline: TimelineResponse }
  | { type: "timeline-error"; error: string }
  | { type: "set-hide"; value: boolean }
  | { type: "set-verify"; key: string | null }
  | { type: "set-recipient"; recipient: Recipient }
  | { type: "set-note"; value: string }
  | { type: "set-appendix"; value: boolean }
  | { type: "report-loading" }
  | { type: "report-success"; report: SavedReport }
  | { type: "report-error"; error: string }
  | { type: "patch-report"; field: ReportField; value: string }
  | { type: "resolve-account"; localId: string; choice: Exclude<AccountChoice, ""> }
  | { type: "reset-account-choice"; localId: string }
  | { type: "set-account-link"; account: string; linkedTo: string }
  | { type: "set-account-include"; account: string; include: boolean }
  | { type: "set-undated-ack"; keys: string[] | null }
  | { type: "timeline-pending"; value: boolean };

export const initialState: State = {
  step: 1,
  consent: false,
  platformDraft: "Chat app",
  accountDraft: "",
  referenceDateDraft: "",
  images: [],
  notices: [],
  timeline: null,
  timelineLoading: false,
  timelineRefreshing: false,
  timelinePending: false,
  timelineError: null,
  accountLinks: [],
  undatedAckKeys: null,
  hideContent: false,
  verifyKey: null,
  reporterNote: "",
  recipient: "platform",
  reports: {},
  reportLoading: false,
  reportError: null,
  attachAppendix: false,
};
