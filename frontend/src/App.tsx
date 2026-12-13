import { useEffect, useRef } from "react";
import { HideContentToggle } from "./components/HideContent";
import { PrintReport } from "./components/PrintReport";
import { Stepper } from "./components/Stepper";
import { DISCLAIMER } from "./copy";
import { useReceipts } from "./state/store";
import { EvidenceLog } from "./steps/EvidenceLog";
import { Report } from "./steps/Report";
import { Upload } from "./steps/Upload";

export function App() {
  const { state } = useReceipts();
  const shownStep = useRef(state.step);

  useEffect(() => {
    if (shownStep.current === state.step) return;
    shownStep.current = state.step;
    window.scrollTo({ top: 0, behavior: "instant" });
    if (document.activeElement && document.activeElement !== document.body) return;
    document.querySelector<HTMLElement>("#content h2")?.focus({ preventScroll: true });
  }, [state.step]);

  return (
    <>
      <div className="shell no-print">
        <a className="skip" href="#content">
          Skip to content
        </a>
        <header className="topbar">
          <div className="brand-row">
            <h1>Receipts</h1>
            {(state.step === 2 || state.step === 3) && <HideContentToggle />}
          </div>
          <Stepper />
        </header>
        <main id="content">
          {state.step === 1 && <Upload />}
          {state.step === 2 && <EvidenceLog />}
          {state.step === 3 && <Report />}
        </main>
        <footer className="site-footer">
          <p>Closing this tab deletes everything.</p>
          <p>{DISCLAIMER}</p>
        </footer>
      </div>
      <PrintReport />
    </>
  );
}
