import { plural } from "../format";
import { filledCount } from "../state/entries";
import { useReceipts } from "../state/store";
import type { ImageItem } from "../state/types";
import { AccountResolution } from "./AccountResolution";
import { ScreenshotDateField } from "./Fields";
import { MessageEditor } from "./MessageEditor";
import { SensitiveImage } from "./Sensitive";

function statusLabel(image: ImageItem): string {
  if (image.status === "reading") return "Reading";
  const count = filledCount(image);
  const amount = plural(count, "message", "messages");
  if (image.kind === "manual") return `Added by hand · ${amount}`;
  if (image.status === "failed") {
    if (count === 0) return "Failed";
    return `Failed · ${amount} added by hand`;
  }
  return `Done · ${amount}`;
}

export function ShotCard({ image }: { image: ImageItem }) {
  const { state, dispatch, removeImage } = useReceipts();
  const showEditor = image.kind === "manual" || image.manualOpen;

  function openByHand() {
    if (image.messages.length === 0) {
      dispatch({ type: "add-message", localId: image.localId });
      return;
    }
    dispatch({ type: "patch-image", localId: image.localId, manualOpen: true });
  }

  return (
    <article className="shot-card" id={image.kind === "manual" ? "manual-entry" : `shot-${image.localId}`}>
      <div className="shot-preview">
        {image.previewUrl ? (
          <SensitiveImage src={image.previewUrl} alt={`Screenshot ${image.fileName}`} hide={state.hideContent} />
        ) : (
          <p className="empty-shot">No image</p>
        )}
      </div>
      <div className="shot-body">
        <div className="shot-head">
          <span className="shot-name">{image.fileName}</span>
          <span className={image.status === "reading" ? "status status-reading" : "status"} aria-live="polite">
            {statusLabel(image)}
          </span>
          {image.kind === "file" && image.status === "done" && <span className="quiet">{image.sample ? `Sample, read earlier by ${image.model}` : image.model}</span>}
          <button type="button" className="text-button" onClick={() => removeImage(image.localId)}>
            Remove
          </button>
        </div>
        <div className="pair">
          <label className="field">
            <span>Platform</span>
            <input
              value={image.platform}
              autoComplete="off"
              onChange={(event) => dispatch({ type: "patch-image", localId: image.localId, platform: event.target.value })}
            />
          </label>
          <ScreenshotDateField
            value={image.referenceDate}
            onChange={(value) => dispatch({ type: "patch-image", localId: image.localId, referenceDate: value })}
          />
        </div>
        <AccountResolution image={image} />
        {image.error && <p className="quiet">{image.error}</p>}
        {image.status === "failed" && (
          <button type="button" className="text-button" onClick={openByHand}>
            Couldn't read this one - add messages by hand
          </button>
        )}
        {showEditor &&
          image.messages.map((_, index) => <MessageEditor key={`${image.localId}-${index}`} image={image} index={index} />)}
        {showEditor && (
          <button type="button" className="text-button" onClick={() => dispatch({ type: "add-message", localId: image.localId })}>
            Add another message
          </button>
        )}
      </div>
    </article>
  );
}
