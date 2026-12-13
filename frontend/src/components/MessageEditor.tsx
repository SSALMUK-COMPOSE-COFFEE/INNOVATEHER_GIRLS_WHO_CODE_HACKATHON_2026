import { overrideValue } from "../format";
import { DateInput } from "./DateInput";
import { CategorySelect, SeveritySelect } from "./Fields";
import { SensitiveTextarea } from "./Sensitive";
import { useReceipts } from "../state/store";
import type { ImageItem, MessageDraft } from "../state/types";

export function MessageEditor({ image, index, compact = false }: { image: ImageItem; index: number; compact?: boolean }) {
  const { state, dispatch } = useReceipts();
  const message = image.messages[index];
  if (!message) return null;
  const key = `${image.imageId}:${index}`;
  const entry = state.timeline?.entries.find((item) => item.key === key);
  const active = state.verifyKey === key;

  function patch(next: Partial<MessageDraft>) {
    dispatch({ type: "patch-message", localId: image.localId, index, patch: next });
  }

  return (
    <div className={compact ? `editor editor-compact${active ? " is-active" : ""}` : "editor"} id={`verify-${key}`}>
      <label className="field field-wide">
        <span>When</span>
        <input
          value={message.timestampRaw}
          onChange={(event) => patch({ timestampRaw: event.target.value })}
          placeholder="Dec 2, 10:02 PM"
          autoComplete="off"
        />
      </label>
      {entry?.needs_review && <span className="badge">Needs review</span>}
      <label className="field field-wide">
        <span>Correct date and time</span>
        <DateInput
          type="datetime-local"
          value={message.timestampOverride ?? ""}
          onCommit={(next) => patch({ timestampOverride: overrideValue(next) })}
        />
      </label>
      <label className="field">
        <span>Sender</span>
        <input
          value={message.sender}
          onChange={(event) => patch({ sender: event.target.value })}
          autoComplete="off"
        />
      </label>
      <div className="field">
        <span>Category</span>
        <CategorySelect value={message.category} label={`Category for line ${index + 1}`} onChange={(category) => patch({ category })} />
      </div>
      <div className="field field-wide">
        <span>Message</span>
        <SensitiveTextarea
          value={message.text}
          hide={state.hideContent}
          rows={1}
          label={`Message ${index + 1}`}
          onChange={(text) => patch({ text })}
        />
      </div>
      <div className="field">
        <span>Severity</span>
        <SeveritySelect value={message.severity} label={`Severity for line ${index + 1}`} onChange={(severity) => patch({ severity })} />
      </div>
      <label className="check">
        <input type="checkbox" checked={message.include} onChange={(event) => patch({ include: event.target.checked })} />
        <span>Include in the log</span>
      </label>
      <button
        type="button"
        className="text-button"
        onClick={() => dispatch({ type: "remove-message", localId: image.localId, index })}
      >
        Remove line
      </button>
    </div>
  );
}
