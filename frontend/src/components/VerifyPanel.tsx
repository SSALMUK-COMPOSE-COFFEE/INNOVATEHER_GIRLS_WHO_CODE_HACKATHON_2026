import { useEffect, useRef } from "react";
import { findImage } from "../state/entries";
import { useReceipts } from "../state/store";
import { AccountResolution } from "./AccountResolution";
import { ScreenshotDateField } from "./Fields";
import { MessageEditor } from "./MessageEditor";
import { SensitiveImage } from "./Sensitive";

export function VerifyPanel() {
  const { state, dispatch } = useReceipts();
  const panelRef = useRef<HTMLElement>(null);
  const verifyKey = state.verifyKey;
  const entry = state.timeline?.entries.find((item) => item.key === verifyKey) ?? null;
  const imageId = entry?.image_id ?? (verifyKey ? verifyKey.slice(0, verifyKey.lastIndexOf(":")) : "");
  const image = verifyKey ? findImage(state.images, imageId, entry ? entry.image_index : null) : undefined;

  useEffect(() => {
    if (!verifyKey) return;
    panelRef.current?.focus();
    document.getElementById(`verify-${verifyKey}`)?.scrollIntoView({ block: "nearest" });
  }, [verifyKey]);

  useEffect(() => {
    if (!verifyKey) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") dispatch({ type: "set-verify", key: null });
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [verifyKey, dispatch]);

  if (!verifyKey) return null;

  return (
    <section className="verify" tabIndex={-1} ref={panelRef} aria-label="Check against the screenshot">
      <div className="verify-banner">
        <div className="verify-head">
          <h3>Check against the screenshot</h3>
          <button type="button" className="text-button" onClick={() => dispatch({ type: "set-verify", key: null })}>
            Close
          </button>
        </div>
        <p className="hint">AI can misread words. Check each line against the original.</p>
      </div>
      <div className="verify-shot">
        {image?.previewUrl ? (
          <SensitiveImage src={image.previewUrl} alt={`Screenshot ${image.fileName}`} hide={state.hideContent} />
        ) : (
          <p>This line has no screenshot. The words below were added by hand.</p>
        )}
      </div>
      <div className="verify-lines">
        {image ? (
          <>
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
            {image.messages.length === 0 && <p>No lines were read from this screenshot yet.</p>}
            {image.messages.map((_, index) => (
              <MessageEditor key={`${image.localId}-${index}`} image={image} index={index} compact />
            ))}
            <button type="button" className="text-button" onClick={() => dispatch({ type: "add-message", localId: image.localId })}>
              Add a line
            </button>
          </>
        ) : (
          <p>That screenshot is no longer on this page.</p>
        )}
      </div>
    </section>
  );
}
