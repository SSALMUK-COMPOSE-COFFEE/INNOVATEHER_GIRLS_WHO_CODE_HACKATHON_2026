import { useReceipts } from "../state/store";

export function HideContentToggle() {
  const { state, dispatch } = useReceipts();
  return (
    <div className="hide-toggle">
      <button
        type="button"
        role="switch"
        aria-checked={state.hideContent}
        onClick={() => dispatch({ type: "set-hide", value: !state.hideContent })}
      >
        <span>Hard to look at? Hide content</span>
        <span className="switch-state">{state.hideContent ? "On" : "Off"}</span>
      </button>
    </div>
  );
}

export function HideNote() {
  const { state } = useReceipts();
  if (!state.hideContent) return null;
  return (
    <p className="hint">
      Message text and screenshots are blurred. Click a blurred block, or press and hold it, to read just that one.
    </p>
  );
}
