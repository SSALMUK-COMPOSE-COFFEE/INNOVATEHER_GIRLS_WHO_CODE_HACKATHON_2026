import { reportGate } from "../state/accounts";
import { canBuildLog } from "../state/entries";
import { useReceipts } from "../state/store";
import type { Step } from "../state/types";

const STEPS: { step: Step; label: string }[] = [
  { step: 1, label: "Upload" },
  { step: 2, label: "Evidence log" },
  { step: 3, label: "Report" },
];

export function Stepper() {
  const { state, dispatch } = useReceipts();
  const ready = canBuildLog(state.images);
  const reportReady = reportGate(state).ready;

  function enabled(step: Step): boolean {
    if (step === state.step) return true;
    if (step === 1) return true;
    if (step === 2) return ready || state.timeline !== null || state.step > 1;
    return reportReady;
  }

  return (
    <nav className="stepper" aria-label="Steps">
      <ol>
        {STEPS.map((item) => {
          const open = enabled(item.step);
          return (
            <li key={item.step}>
              <button
                type="button"
                aria-current={state.step === item.step ? "step" : undefined}
                disabled={!open}
                onClick={() => dispatch({ type: "set-step", step: item.step })}
              >
                <span className="step-index">{item.step}</span>
                <span className="step-label">{item.label}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
