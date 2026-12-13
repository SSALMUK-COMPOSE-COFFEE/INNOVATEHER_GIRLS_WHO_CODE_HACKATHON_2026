import { reportGate, sameKeys } from "../state/accounts";
import { useReceipts } from "../state/store";

export function ReportGate() {
  const { state, dispatch } = useReceipts();
  const gate = reportGate(state);
  if (gate.problems.length === 0 && gate.undatedKeys.length === 0) return null;
  const checked = gate.undatedKeys.length > 0 && state.undatedAckKeys !== null && sameKeys(state.undatedAckKeys, gate.undatedKeys);

  function jump(localId: string) {
    dispatch({ type: "set-step", step: 2 });
    window.setTimeout(() => {
      const node = document.getElementById(`account-issue-${localId}`);
      if (!node) return;
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      node.scrollIntoView({ block: "start", behavior: reduce ? "auto" : "smooth" });
      if (node instanceof HTMLElement) node.focus();
    }, 50);
  }

  return (
    <div className={gate.problems.length > 0 || !gate.undatedOk ? "warning" : "hint"} role="status">
      {gate.problems.length > 0 && (
        <>
          <p>The report stays blocked until every account below is confirmed.</p>
          <ul className="warning-list">
            {gate.problems.map((problem) => (
              <li key={problem.localId}>
                <span>
                  {problem.fileName}: {problem.text}
                </span>{" "}
                <button type="button" className="text-button" onClick={() => jump(problem.localId)}>
                  Go to this screenshot
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      {gate.undatedKeys.length > 0 && (
        <label className="check">
          <input
            type="checkbox"
            checked={checked}
            onChange={(event) =>
              dispatch({ type: "set-undated-ack", keys: event.target.checked ? gate.undatedKeys : null })
            }
          />
          <span>
            {`I do not know the exact date for these ${gate.undatedKeys.length} lines. Print them as "Date not confirmed".`}
          </span>
        </label>
      )}
    </div>
  );
}
