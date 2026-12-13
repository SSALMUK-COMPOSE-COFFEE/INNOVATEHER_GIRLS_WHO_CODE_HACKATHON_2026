import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  type Dispatch,
  type ReactNode,
} from "react";
import { extractImage, postReport, postTimeline } from "../api";
import { sha256Hex } from "../hash";
import { isAllowedImage, MAX_IMAGE_BYTES } from "../files";
import { loadSamples, SAMPLE_ACCOUNT } from "../samples";
import { accountProblems, sameKeys, undatedKeys } from "./accounts";
import { blankMessage, buildTimelineRequest, timelineSignature } from "./entries";
import { reducer } from "./reducer";
import type { TimelineResponse } from "../types";
import { initialState, type Action, type ImageItem, type Notice, type State } from "./types";

interface StoreApi {
  state: State;
  dispatch: Dispatch<Action>;
  addFiles: (list: FileList | File[]) => Promise<void>;
  addSamples: () => Promise<void>;
  addManual: () => void;
  removeImage: (localId: string) => void;
  refreshTimeline: () => Promise<TimelineResponse | null>;
  draftReport: () => Promise<void>;
}

const StoreContext = createContext<StoreApi | null>(null);

let localSeq = 0;
let noticeSeq = 0;

function nextLocalId(): string {
  localSeq += 1;
  return `local-${Date.now().toString(36)}-${localSeq}`;
}

function nextNotice(text: string): Notice {
  noticeSeq += 1;
  return { id: `notice-${noticeSeq}`, text };
}

function describe(error: unknown, fallback: string): string {
  if (error instanceof TypeError) return "The server could not be reached. Your screenshots are still on this page.";
  if (error instanceof Error && error.message.trim()) return error.message;
  return fallback;
}

export function StoreProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initialState);
  const stateRef = useRef(state);
  stateRef.current = state;
  const hashesRef = useRef(new Set<string>());
  const orderRef = useRef(0);
  const queueRef = useRef<Array<{ localId: string; file: File }>>([]);
  const activeRef = useRef(0);
  const pumpRef = useRef<() => void>(() => {});
  const timelineRequest = useRef(0);
  const reportRequest = useRef(0);
  const booted = useRef(false);
  const pendingTimer = useRef<number | null>(null);
  const appliedSig = useRef("");
  const latestTimeline = useRef<TimelineResponse | null>(null);

  pumpRef.current = () => {
    while (activeRef.current < 3 && queueRef.current.length > 0) {
      const job = queueRef.current.shift();
      if (!job) return;
      activeRef.current += 1;
      void (async () => {
        try {
          const result = await extractImage(job.file);
          dispatch({ type: "extract-finished", localId: job.localId, result });
        } catch (error) {
          dispatch({
            type: "extract-failed",
            localId: job.localId,
            error: describe(error, "This screenshot could not be read."),
          });
        } finally {
          activeRef.current -= 1;
          pumpRef.current();
        }
      })();
    }
  };

  const addFiles = useCallback(async (list: FileList | File[]) => {
    const files = [...list];
    if (!stateRef.current.consent) {
      dispatch({ type: "notice", notice: nextNotice("Tick the consent box before adding screenshots.") });
      return;
    }
    for (const file of files) {
      if (!isAllowedImage(file)) {
        dispatch({ type: "notice", notice: nextNotice("Only PNG, JPEG, and WebP images can be added.") });
        continue;
      }
      if (file.size > MAX_IMAGE_BYTES) {
        dispatch({ type: "notice", notice: nextNotice("This file is over 10 MB, so it was not added.") });
        continue;
      }
      let contentHash = "";
      try {
        contentHash = await sha256Hex(file);
      } catch {
        dispatch({ type: "notice", notice: nextNotice("This file could not be checked, so it was not added.") });
        continue;
      }
      if (hashesRef.current.has(contentHash)) {
        dispatch({ type: "notice", notice: nextNotice(`Duplicate screenshot skipped: ${file.name}`) });
        continue;
      }
      hashesRef.current.add(contentHash);
      const localId = nextLocalId();
      const order = orderRef.current;
      orderRef.current += 1;
      const current = stateRef.current;
      const image: ImageItem = {
        localId,
        imageId: contentHash,
        contentHash,
        order,
        fileName: file.name,
        previewUrl: URL.createObjectURL(file),
        platform: current.platformDraft.trim() || "Chat app",
        account: current.accountDraft.trim(),
        typedAccount: current.accountDraft.trim(),
        readNames: [],
        linkedTo: "",
        accountConfirmed: false,
        accountChoice: "",
        referenceDate: current.referenceDateDraft,
        status: "reading",
        model: null,
        error: null,
        messages: [],
        manualOpen: false,
        kind: "file",
      };
      dispatch({ type: "add-image", image });
      queueRef.current.push({ localId, file });
      pumpRef.current();
    }
  }, []);

  const samplesBusy = useRef(false);
  const addSamples = useCallback(async () => {
    if (samplesBusy.current) return;
    samplesBusy.current = true;
    try {
      const samples = await loadSamples();
      for (const { file, referenceDate, result } of samples) {
        const contentHash = result.image_id;
        if (hashesRef.current.has(contentHash)) {
          dispatch({ type: "notice", notice: nextNotice(`Duplicate screenshot skipped: ${file.name}`) });
          continue;
        }
        hashesRef.current.add(contentHash);
        const localId = nextLocalId();
        const order = orderRef.current;
        orderRef.current += 1;
        const image: ImageItem = {
          localId,
          imageId: contentHash,
          contentHash,
          order,
          fileName: file.name,
          previewUrl: URL.createObjectURL(file),
          platform: "Chat app",
          account: SAMPLE_ACCOUNT,
          typedAccount: SAMPLE_ACCOUNT,
          readNames: [],
          linkedTo: "",
          accountConfirmed: false,
          accountChoice: "",
          referenceDate,
          status: "reading",
          model: null,
          error: null,
          messages: [],
          manualOpen: false,
          kind: "file",
          sample: true,
        };
        dispatch({ type: "add-image", image });
        dispatch({ type: "extract-finished", localId, result });
      }
    } catch {
      dispatch({ type: "notice", notice: nextNotice("The sample screenshots could not be loaded. Try again.") });
    } finally {
      samplesBusy.current = false;
    }
  }, []);

  const addManual = useCallback(() => {
    const existing = stateRef.current.images.find((image) => image.kind === "manual");
    if (existing) {
      dispatch({ type: "add-message", localId: existing.localId });
      return;
    }
    const order = orderRef.current;
    orderRef.current += 1;
    const current = stateRef.current;
    const image: ImageItem = {
      localId: nextLocalId(),
      imageId: "manual",
      contentHash: null,
      order,
      fileName: "Added by hand",
      previewUrl: null,
      platform: current.platformDraft.trim() || "Chat app",
      account: current.accountDraft.trim(),
      typedAccount: current.accountDraft.trim(),
      readNames: [],
      linkedTo: "",
      accountConfirmed: current.accountDraft.trim().length > 0,
      accountChoice: "",
      referenceDate: current.referenceDateDraft,
      status: "done",
      model: null,
      error: null,
      messages: [blankMessage()],
      manualOpen: true,
      kind: "manual",
    };
    dispatch({ type: "add-image", image });
  }, []);

  const removeImage = useCallback((localId: string) => {
    const image = stateRef.current.images.find((item) => item.localId === localId);
    if (!image) return;
    if (image.previewUrl) URL.revokeObjectURL(image.previewUrl);
    if (image.contentHash) hashesRef.current.delete(image.contentHash);
    queueRef.current = queueRef.current.filter((job) => job.localId !== localId);
    dispatch({ type: "remove-image", localId });
  }, []);

  const refreshTimeline = useCallback(async () => {
    const id = timelineRequest.current + 1;
    timelineRequest.current = id;
    const images = stateRef.current.images;
    const links = stateRef.current.accountLinks;
    const signature = timelineSignature(images, links);
    dispatch({ type: "timeline-loading" });
    try {
      const timeline = await postTimeline(buildTimelineRequest(images, links));
      if (timelineRequest.current !== id) return null;
      latestTimeline.current = timeline;
      appliedSig.current = signature;
      dispatch({ type: "timeline-success", timeline });
      return timeline;
    } catch (error) {
      if (timelineRequest.current !== id) return null;
      dispatch({
        type: "timeline-error",
        error: describe(error, "The evidence log could not be built. Your screenshots are still on this page."),
      });
      return null;
    }
  }, []);

  const obtainTimeline = useCallback(async () => {
    for (let attempt = 0; attempt < 4; attempt += 1) {
      if (pendingTimer.current !== null) {
        window.clearTimeout(pendingTimer.current);
        pendingTimer.current = null;
        dispatch({ type: "timeline-pending", value: false });
      }
      const wanted = timelineSignature(stateRef.current.images, stateRef.current.accountLinks);
      if (latestTimeline.current && appliedSig.current === wanted) return latestTimeline.current;
      const timeline = await refreshTimeline();
      const still = timelineSignature(stateRef.current.images, stateRef.current.accountLinks);
      if (timeline && appliedSig.current === still) return timeline;
    }
    return null;
  }, [refreshTimeline]);

  const draftReport = useCallback(async () => {
    const id = reportRequest.current + 1;
    reportRequest.current = id;
    dispatch({ type: "report-loading" });
    try {
      const timeline = await obtainTimeline();
      if (reportRequest.current !== id) return;
      if (!timeline) {
        dispatch({
          type: "report-error",
          error: "The evidence log is still updating. Try the draft again in a moment.",
        });
        return;
      }
      const current = stateRef.current;
      if (accountProblems(current.images).length > 0) {
        dispatch({ type: "report-error", error: "Confirm who each screenshot is with before drafting." });
        return;
      }
      const keys = undatedKeys(timeline.entries);
      const acked = current.undatedAckKeys !== null && sameKeys(current.undatedAckKeys, keys);
      if (keys.length > 0 && !acked) {
        dispatch({ type: "report-error", error: "Some lines have no confirmed date." });
        return;
      }
      const source = appliedSig.current;
      const response = await postReport({
        recipient: current.recipient,
        entries: timeline.entries,
        reporter_note: current.reporterNote.slice(0, 1000),
        undated_confirmed: keys.length > 0 && acked,
      });
      if (reportRequest.current !== id) return;
      dispatch({
        type: "report-success",
        report: {
          recipient: response.recipient,
          status: response.status,
          model: response.model,
          title: response.title,
          summary: response.summary,
          pattern: response.pattern,
          request: response.request,
          citedIdsUnknown: response.cited_ids_unknown,
          attributionWarnings: response.attribution_warnings,
          source,
        },
      });
    } catch (error) {
      if (reportRequest.current !== id) return;
      dispatch({
        type: "report-error",
        error: describe(error, "The report could not be drafted. Your log is still on this page."),
      });
    }
  }, [obtainTimeline]);

  const signature = useMemo(() => timelineSignature(state.images, state.accountLinks), [state.images, state.accountLinks]);

  useEffect(() => {
    if (state.step < 2) {
      if (pendingTimer.current !== null) {
        window.clearTimeout(pendingTimer.current);
        pendingTimer.current = null;
      }
      dispatch({ type: "timeline-pending", value: false });
      return;
    }
    dispatch({ type: "timeline-pending", value: true });
    const delay = booted.current ? 400 : 0;
    booted.current = true;
    pendingTimer.current = window.setTimeout(() => {
      pendingTimer.current = null;
      dispatch({ type: "timeline-pending", value: false });
      void refreshTimeline();
    }, delay);
    return () => {
      if (pendingTimer.current !== null) {
        window.clearTimeout(pendingTimer.current);
        pendingTimer.current = null;
      }
    };
  }, [state.step, signature, refreshTimeline]);

  const value = useMemo(
    () => ({ state, dispatch, addFiles, addSamples, addManual, removeImage, refreshTimeline, draftReport }),
    [state, addFiles, addSamples, addManual, removeImage, refreshTimeline, draftReport],
  );

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useReceipts(): StoreApi {
  const value = useContext(StoreContext);
  if (!value) throw new Error("Receipts store is missing.");
  return value;
}
