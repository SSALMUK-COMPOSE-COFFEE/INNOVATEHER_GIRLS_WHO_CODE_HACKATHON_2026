import { asCategory, asSeverity } from "../types";
import {
  applyAccountDraft,
  filedAccount,
  resetAccountChoice,
  resolveAccount,
  sameAccount,
  settleAccount,
  undatedKeys,
  upsertLink,
  sameKeys,
} from "./accounts";
import { blankMessage } from "./entries";
import { initialState, type Action, type ImageItem, type MessageDraft, type State } from "./types";

function mapImage(state: State, localId: string, update: (image: ImageItem) => ImageItem): State {
  return {
    ...state,
    images: state.images.map((image) => (image.localId === localId ? update(image) : image)),
  };
}

function cleanPatch(patch: Partial<MessageDraft>): Partial<MessageDraft> {
  const next: Partial<MessageDraft> = { ...patch };
  if (patch.category !== undefined) next.category = asCategory(patch.category);
  if (patch.severity !== undefined) next.severity = asSeverity(patch.severity);
  if (patch.timestampOverride === "") next.timestampOverride = null;
  return next;
}

export function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "set-consent":
      return { ...state, consent: action.value };
    case "set-platform-draft":
      return { ...state, platformDraft: action.value };
    case "set-account-draft":
      return { ...state, accountDraft: action.value };
    case "set-reference-draft":
      return { ...state, referenceDateDraft: action.value };
    case "notice":
      return { ...state, notices: [...state.notices, action.notice].slice(-8) };
    case "clear-notices":
      return { ...state, notices: [] };
    case "add-image":
      return { ...state, images: [...state.images, action.image] };
    case "remove-image": {
      const image = state.images.find((item) => item.localId === action.localId);
      const verifyKey = image && state.verifyKey?.startsWith(`${image.imageId}:`) ? null : state.verifyKey;
      return {
        ...state,
        verifyKey,
        images: state.images.filter((item) => item.localId !== action.localId),
      };
    }
    case "extract-finished":
      return mapImage(state, action.localId, (image) => {
        const failed = action.result.status !== "ok";
        if (failed) {
          return {
            ...image,
            imageId: action.result.image_id || image.imageId,
            status: "failed",
            model: action.result.model,
            error: action.result.error || "The image could not be read.",
            readNames: [],
            account: "",
            linkedTo: "",
            accountConfirmed: false,
            accountChoice: "",
            messages: image.messages,
            manualOpen: image.manualOpen,
          };
        }
        const messages = action.result.messages.map((message) => ({
          timestampRaw: message.timestamp_raw,
          timestampOverride: null,
          sender: message.sender || "them",
          text: message.text,
          category: asCategory(message.category),
          severity: asSeverity(message.severity),
          include: true,
        }));
        return {
          ...image,
          ...settleAccount(image, messages),
          imageId: action.result.image_id || image.imageId,
          status: "done",
          model: action.result.model,
          error: null,
          messages,
          manualOpen: false,
        };
      });
    case "extract-failed":
      return mapImage(state, action.localId, (image) => ({
        ...image,
        status: "failed",
        model: null,
        error: action.error,
        readNames: [],
        account: "",
        linkedTo: "",
        accountConfirmed: false,
        accountChoice: "",
      }));
    case "patch-image":
      return mapImage(state, action.localId, (image) => {
        const next = action.account === undefined ? image : applyAccountDraft(image, action.account);
        return {
          ...next,
          platform: action.platform === undefined ? next.platform : action.platform,
          referenceDate: action.referenceDate === undefined ? next.referenceDate : action.referenceDate,
          manualOpen: action.manualOpen === undefined ? next.manualOpen : action.manualOpen,
        };
      });
    case "resolve-account": {
      const current = state.images.find((image) => image.localId === action.localId);
      if (!current) return state;
      const next = resolveAccount(current, action.choice);
      if (next === current) return state;
      let images = state.images.map((image) => (image.localId === current.localId ? next : image));
      let accountLinks = state.accountLinks;
      if (action.choice === "linked" && next.linkedTo.trim()) {
        accountLinks = upsertLink(accountLinks, next.account, next.linkedTo);
        images = images.map((image) => (sameAccount(image.account, next.account) ? { ...image, linkedTo: next.linkedTo } : image));
        images = images.map((image) => (image.localId === current.localId ? next : image));
      }
      return { ...state, images, accountLinks };
    }
    case "reset-account-choice": {
      const current = state.images.find((image) => image.localId === action.localId);
      if (!current) return state;
      const next = resetAccountChoice(current);
      const clearLink = current.accountChoice === "linked";
      const names = clearLink ? [current.account, ...current.readNames] : [];
      const images = state.images.map((image) => {
        if (image.localId === current.localId) return next;
        if (clearLink && names.some((name) => name.trim() && sameAccount(image.account, name))) {
          return {
            ...image,
            linkedTo: "",
            accountChoice: image.accountChoice === "linked" ? "shown" : image.accountChoice,
          };
        }
        return image;
      });
      const accountLinks = clearLink
        ? state.accountLinks.filter((item) => !names.some((name) => name.trim() && sameAccount(item.account, name)))
        : state.accountLinks;
      return { ...state, images, accountLinks };
    }
    case "set-account-link": {
      const linkedTo = action.linkedTo.trim();
      if (linkedTo && sameAccount(linkedTo, action.account)) return state;
      const accountLinks = upsertLink(state.accountLinks, action.account, linkedTo);
      const images = state.images.map((image) => {
        if (!sameAccount(image.account, action.account)) return image;
        if (!linkedTo && image.accountChoice === "linked") return { ...image, linkedTo: "", accountChoice: "shown" as const };
        return { ...image, linkedTo };
      });
      return { ...state, accountLinks, images };
    }
    case "set-account-include":
      return {
        ...state,
        images: state.images.map((image) => ({
          ...image,
          messages: image.messages.map((message) => {
            if (!message.text.trim()) return message;
            if (!sameAccount(filedAccount(image, message.sender), action.account)) return message;
            return { ...message, include: action.include };
          }),
        })),
      };
    case "set-undated-ack":
      return { ...state, undatedAckKeys: action.keys };
    case "timeline-pending":
      if (state.timelinePending === action.value) return state;
      return { ...state, timelinePending: action.value };
    case "add-message":
      return mapImage(state, action.localId, (image) => ({
        ...image,
        manualOpen: true,
        messages: [...image.messages, blankMessage()],
      }));
    case "remove-message":
      return mapImage(state, action.localId, (image) => ({
        ...image,
        messages: image.messages.filter((_, index) => index !== action.index),
      }));
    case "patch-message":
      return mapImage(state, action.localId, (image) => {
        if (!image.messages[action.index]) return image;
        const patch = cleanPatch(action.patch);
        return {
          ...image,
          messages: image.messages.map((message, index) => (index === action.index ? { ...message, ...patch } : message)),
        };
      });
    case "set-step":
      return { ...state, step: action.step };
    case "timeline-loading":
      if (state.timeline) return { ...state, timelineRefreshing: true, timelineError: null };
      return { ...state, timelineLoading: true, timelineRefreshing: false, timelineError: null };
    case "timeline-success": {
      const keys = undatedKeys(action.timeline.entries);
      const ack = state.undatedAckKeys && sameKeys(state.undatedAckKeys, keys) ? state.undatedAckKeys : null;
      return {
        ...state,
        timeline: action.timeline,
        timelineLoading: false,
        timelineRefreshing: false,
        timelineError: null,
        undatedAckKeys: ack,
      };
    }
    case "timeline-error":
      return { ...state, timelineLoading: false, timelineRefreshing: false, timelineError: action.error };
    case "set-hide":
      return { ...state, hideContent: action.value };
    case "set-verify":
      return { ...state, verifyKey: action.key };
    case "set-recipient":
      return { ...state, recipient: action.recipient, reportError: null };
    case "set-note":
      return { ...state, reporterNote: action.value.slice(0, 1000) };
    case "set-appendix":
      return { ...state, attachAppendix: action.value };
    case "report-loading":
      return { ...state, reportLoading: true, reportError: null };
    case "report-success":
      return {
        ...state,
        reportLoading: false,
        reportError: null,
        reports: { ...state.reports, [action.report.recipient]: action.report },
      };
    case "report-error":
      return { ...state, reportLoading: false, reportError: action.error };
    case "patch-report": {
      const current = state.reports[state.recipient];
      if (!current) return state;
      return {
        ...state,
        reports: {
          ...state.reports,
          [state.recipient]: { ...current, [action.field]: action.value },
        },
      };
    }
    default:
      return unreachable(action);
  }
}

function unreachable(action: never): State {
  void action;
  return initialState;
}
