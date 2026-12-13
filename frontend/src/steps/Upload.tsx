import { useState, type DragEvent } from "react";
import { ScreenshotDateField } from "../components/Fields";
import { ShotCard } from "../components/ShotCard";
import { SAMPLE_ACCOUNT } from "../samples";
import { canBuildLog } from "../state/entries";
import { useReceipts } from "../state/store";

export function Upload() {
  const { state, dispatch, addFiles, addSamples, addManual } = useReceipts();
  const [over, setOver] = useState(false);
  const [loadingSamples, setLoadingSamples] = useState(false);
  const ready = canBuildLog(state.images);
  const reading = state.images.some((image) => image.status === "reading");

  function dragEnter(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    if (state.consent) setOver(true);
  }

  function dragLeave(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    const next = event.relatedTarget;
    if (next instanceof Node && event.currentTarget.contains(next)) return;
    setOver(false);
  }

  function drop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setOver(false);
    void addFiles(event.dataTransfer.files);
  }

  return (
    <section className="step">
      <h2 tabIndex={-1}>Make a clear record from the screenshots you already have.</h2>
      <p className="lede">
        Receipts reads each image and lines the messages up by time and account, so you can correct them in one place
        and draft a report. Closing this tab deletes the images and the draft.
      </p>
      <div className="sample-box">
        <div>
          <h3>No screenshots to hand?</h3>
          <p>
            Open 10 invented screenshots. The AI read them earlier and the results are saved, so nothing is uploaded at
            this step. They open as if you had typed "{SAMPLE_ACCOUNT}" as the reported account.
          </p>
        </div>
        <button
          type="button"
          className="button"
          disabled={loadingSamples}
          onClick={() => {
            setLoadingSamples(true);
            void addSamples().finally(() => setLoadingSamples(false));
          }}
        >
          {loadingSamples ? "Loading samples" : "Try with samples"}
        </button>
      </div>
      {import.meta.env.VITE_PUBLIC_DEMO === "1" && (
        <p className="notice demo-notice">
          This is a public hackathon demo. Please do not upload real evidence or anyone's personal information here.
        </p>
      )}
      <label className="consent">
        <input
          type="checkbox"
          checked={state.consent}
          onChange={(event) => dispatch({ type: "set-consent", value: event.target.checked })}
        />
        <span>
          I understand these screenshots are sent to an AI model (via OpenRouter) only to read the text. Receipts does
          not store the images or the results. Everything is gone when this tab closes.
        </span>
      </label>
      <div className="pair draft-row">
        <label className="field">
          <span>Platform</span>
          <input
            value={state.platformDraft}
            autoComplete="off"
            onChange={(event) => dispatch({ type: "set-platform-draft", value: event.target.value })}
          />
        </label>
        <label className="field">
          <span>Reported account</span>
          <input
            value={state.accountDraft}
            autoComplete="off"
            placeholder="Username at the top of the chat"
            onChange={(event) => dispatch({ type: "set-account-draft", value: event.target.value })}
          />
        </label>
        <ScreenshotDateField
          value={state.referenceDateDraft}
          onChange={(value) => dispatch({ type: "set-reference-draft", value })}
        />
      </div>
      <p className="quiet">These apply to the screenshots you add next. You can change them on each screenshot afterwards.</p>
      <div
        className={over ? "dropzone is-over" : state.consent ? "dropzone" : "dropzone is-disabled"}
        onDragEnter={dragEnter}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={dragLeave}
        onDrop={drop}
        aria-disabled={!state.consent}
      >
        <label className="file-picker">
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
            multiple
            disabled={!state.consent}
            onChange={(event) => {
              if (event.target.files) void addFiles(event.target.files);
              event.target.value = "";
            }}
          />
          <span className="button">Choose images</span>
        </label>
        <p>{state.consent ? "Drop screenshots here, or choose images." : "Tick the box above before adding screenshots."}</p>
        <p className="quiet">PNG, JPEG, or WebP. Up to 10 MB each.</p>
      </div>
      <div className="actions">
        <button
          type="button"
          className="button secondary"
          onClick={() => {
            addManual();
            window.setTimeout(() => {
              document.getElementById("manual-entry")?.scrollIntoView({ block: "nearest" });
            }, 0);
          }}
        >
          Add messages manually
        </button>
      </div>
      {state.notices.length > 0 && (
        <div className="notices" aria-live="polite">
          {state.notices.map((notice) => (
            <p key={notice.id} className="notice">
              {notice.text}
            </p>
          ))}
          <button type="button" className="text-button" onClick={() => dispatch({ type: "clear-notices" })}>
            Dismiss
          </button>
        </div>
      )}
      {state.images.length > 0 && (
        <>
          <h3 className="subhead">Screenshots</h3>
          <div className="shot-list">
            {state.images.map((image) => (
              <ShotCard key={image.localId} image={image} />
            ))}
          </div>
        </>
      )}
      {reading && <p className="quiet">Screenshots are being read. You can build the log as soon as one is finished.</p>}
      <div className="actions">
        <button type="button" className="button" disabled={!ready} onClick={() => dispatch({ type: "set-step", step: 2 })}>
          Build evidence log
        </button>
      </div>
      {!ready && <p className="quiet">Add at least one screenshot that has been read, or write a message by hand.</p>}
    </section>
  );
}
