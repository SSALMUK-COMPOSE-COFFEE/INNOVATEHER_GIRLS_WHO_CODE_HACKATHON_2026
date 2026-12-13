import { useState, type MouseEvent } from "react";
import { formatStamp, overrideValue, relativeStamp, showRawStamp, toLocalInput } from "../format";
import { accountHeading, linkFor, samePersonLine } from "../state/accounts";
import { findImage, groupByAccount } from "../state/entries";
import { useReceipts } from "../state/store";
import type { ImageItem, MessageDraft } from "../state/types";
import type { TimelineEntry } from "../types";
import { DateInput } from "./DateInput";
import { CategorySelect, SeveritySelect } from "./Fields";
import { SensitiveTextarea } from "./Sensitive";

function rowClick(event: MouseEvent<HTMLTableRowElement>, open: () => void) {
  const target = event.target;
  if (!(target instanceof Element)) return;
  if (target.closest("input, textarea, select, button, a, label")) return;
  open();
}

function Thumb({
  image,
  hide,
  label,
  onOpen,
}: {
  image: ImageItem | undefined;
  hide: boolean;
  label: string;
  onOpen: () => void;
}) {
  return (
    <button type="button" className="thumb" aria-label={`View source screenshot for ${label}`} onClick={onOpen}>
      {image?.previewUrl ? (
        <img src={image.previewUrl} alt="" aria-hidden="true" className={hide ? "blurred" : undefined} />
      ) : (
        <span>No image</span>
      )}
    </button>
  );
}

function WhenCell({
  entry,
  image,
  draft,
  label,
}: {
  entry: TimelineEntry;
  image: ImageItem;
  draft: MessageDraft;
  label: string;
}) {
  const { dispatch } = useReceipts();
  const [open, setOpen] = useState(false);
  const [dating, setDating] = useState(false);
  const shown = draft.timestampOverride
    ? formatStamp(draft.timestampOverride)
    : entry.timestamp_iso
      ? formatStamp(entry.timestamp_iso)
      : "Date needed";
  const value = draft.timestampOverride ?? toLocalInput(entry.timestamp_iso);

  function patch(next: Partial<MessageDraft>) {
    dispatch({ type: "patch-message", localId: image.localId, index: entry.message_index, patch: next });
  }

  return (
    <div className="when">
      <p>{shown}</p>
      {showRawStamp(entry) && <p className="quiet">{`Screenshot shows "${entry.timestamp_raw.trim()}"`}</p>}
      {entry.timestamp_inferred && (
        <p className="quiet">{relativeStamp(entry.timestamp_raw) ? "Using the screenshot date" : "Filled from the previous line"}</p>
      )}
      {entry.needs_review && <span className="badge">Needs review</span>}
      {(dating || (entry.needs_review && !image.referenceDate)) && (
        <label className="inline-date">
          <span>Set screenshot date</span>
          <DateInput
            type="date"
            value={image.referenceDate}
            onCommit={(next) => {
              setDating(true);
              dispatch({ type: "patch-image", localId: image.localId, referenceDate: next });
            }}
          />
        </label>
      )}
      {!open && (
        <button type="button" className="text-button" aria-label={`Edit date and time for ${label}`} onClick={() => setOpen(true)}>
          Edit
        </button>
      )}
      {open && (
        <DateInput
          type="datetime-local"
          aria-label={`Correct date and time for ${label}`}
          value={value}
          onCommit={(next) => patch({ timestampOverride: overrideValue(next) })}
        />
      )}
      {draft.timestampOverride && (
        <button
          type="button"
          className="text-button"
          aria-label={`Reset date and time for ${label}`}
          onClick={() => patch({ timestampOverride: null })}
        >
          Reset
        </button>
      )}
    </div>
  );
}

export function EvidenceTable() {
  const { state, dispatch } = useReceipts();
  const [openDups, setOpenDups] = useState<Record<string, boolean>>({});
  if (!state.timeline) return null;
  const groups = groupByAccount(state.timeline);
  if (groups.length === 0) return null;

  function open(key: string) {
    dispatch({ type: "set-verify", key });
  }

  function patch(image: ImageItem, index: number, next: Partial<MessageDraft>) {
    dispatch({ type: "patch-message", localId: image.localId, index, patch: next });
  }

  return (
    <div className="log">
      <p className="scroll-hint">Swipe sideways to see every column.</p>
      <p className="quiet">Severity runs from 1, the lowest, to 5, the highest.</p>
      {groups.map((group) => {
        const link = linkFor(group.account, state.accountLinks);
        return (
          <section key={group.account || "unconfirmed"} className="account-block">
            <h3>{accountHeading(group.account)}</h3>
            {group.platform && <p className="quiet">{group.platform}</p>}
            {link && <p>{samePersonLine(link)}</p>}
            <div className="table-scroll">
              <table>
                <caption className="sr-only">Evidence for {accountHeading(group.account)}</caption>
                <thead>
                  <tr>
                    <th scope="col" className="col-id">Log ID</th>
                    <th scope="col" className="col-when">When</th>
                    <th scope="col" className="col-sender">Sender</th>
                    <th scope="col">Message</th>
                    <th scope="col" className="col-category">Category</th>
                    <th scope="col" className="col-severity">Severity</th>
                    <th scope="col" className="col-include">Include</th>
                    <th scope="col" className="col-source">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {group.entries.map((entry) => {
                    const image = findImage(state.images, entry.image_id, entry.image_index);
                    const draft = image?.messages[entry.message_index];
                    const label = !draft?.include
                      ? "Not included"
                      : entry.duplicate_of
                        ? `duplicate of ${entry.duplicate_of}`
                        : (entry.log_id ?? "Pending");
                    const active = state.verifyKey === entry.key;
                    const collapsed = Boolean(entry.duplicate_of) && !openDups[entry.key];
                    if (!image || !draft) {
                      return (
                        <tr key={entry.key}>
                          <td colSpan={8}>This line is no longer attached to a screenshot.</td>
                        </tr>
                      );
                    }
                    if (collapsed) {
                      return (
                        <tr
                          key={entry.key}
                          className={active ? "dup is-active" : "dup"}
                          onClick={(event) => rowClick(event, () => open(entry.key))}
                        >
                          <td colSpan={7} data-label="Log ID">
                            <span className="dup-label">duplicate of {entry.duplicate_of}</span>
                            <WhenCell entry={entry} image={image} draft={draft} label={label} />
                            <button
                              type="button"
                              className="text-button"
                              onClick={() => setOpenDups((current) => ({ ...current, [entry.key]: true }))}
                            >
                              Show line
                            </button>
                          </td>
                          <td data-label="Source">
                            <Thumb image={image} hide={state.hideContent} label={label} onOpen={() => open(entry.key)} />
                          </td>
                        </tr>
                      );
                    }
                    return (
                      <tr
                        key={entry.key}
                        className={[entry.duplicate_of ? "dup" : "", active ? "is-active" : ""].filter(Boolean).join(" ") || undefined}
                        onClick={(event) => rowClick(event, () => open(entry.key))}
                      >
                        <td data-label="Log ID">
                          {entry.duplicate_of ? (
                            <>
                              <div>duplicate of {entry.duplicate_of}</div>
                              <button
                                type="button"
                                className="text-button"
                                onClick={() => setOpenDups((current) => ({ ...current, [entry.key]: false }))}
                              >
                                Hide line
                              </button>
                            </>
                          ) : (
                            label
                          )}
                        </td>
                        <td data-label="When">
                          <WhenCell entry={entry} image={image} draft={draft} label={label} />
                        </td>
                        <td data-label="Sender">
                          <input
                            aria-label={`Sender for ${label}`}
                            value={draft.sender}
                            autoComplete="off"
                            onChange={(event) => patch(image, entry.message_index, { sender: event.target.value })}
                          />
                        </td>
                        <td data-label="Message" className="cell-message">
                          <SensitiveTextarea
                            value={draft.text}
                            hide={state.hideContent}
                            label={`Message for ${label}`}
                            rows={1}
                            onChange={(text) => patch(image, entry.message_index, { text })}
                          />
                        </td>
                        <td data-label="Category">
                          <CategorySelect
                            value={draft.category}
                            label={`Category for ${label}`}
                            onChange={(category) => patch(image, entry.message_index, { category })}
                          />
                        </td>
                        <td data-label="Severity">
                          <SeveritySelect
                            value={draft.severity}
                            label={`Severity for ${label}`}
                            onChange={(severity) => patch(image, entry.message_index, { severity })}
                          />
                        </td>
                        <td data-label="Include">
                          <label className="include-hit">
                            <input
                              type="checkbox"
                              aria-label={`Include ${label} in the report`}
                              checked={draft.include}
                              onChange={(event) => patch(image, entry.message_index, { include: event.target.checked })}
                            />
                          </label>
                        </td>
                        <td data-label="Source">
                          <Thumb image={image} hide={state.hideContent} label={label} onOpen={() => open(entry.key)} />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </div>
  );
}
