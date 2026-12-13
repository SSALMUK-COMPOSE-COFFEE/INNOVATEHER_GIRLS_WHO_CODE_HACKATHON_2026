import { AccountCards } from "../components/AccountCards";
import { AccountResolution } from "../components/AccountResolution";
import { EvidenceTable } from "../components/EvidenceTable";
import { HideNote } from "../components/HideContent";
import { ReportGate } from "../components/ReportGate";
import { SummaryBar } from "../components/SummaryBar";
import { VerifyPanel } from "../components/VerifyPanel";
import { anyYearAssumed, assumedYear, yearAssumptionNote } from "../format";
import { blockingText, hasIncludedContent, isGroupImage, reportGate } from "../state/accounts";
import { useReceipts } from "../state/store";

export function EvidenceLog() {
  const { state, dispatch, refreshTimeline } = useReceipts();
  const reading = state.images.some((image) => image.status === "reading");
  const timeline = state.timeline;
  const gate = reportGate(state);
  const issues = state.images.filter(
    (image) => hasIncludedContent(image) && (blockingText(image) || image.accountChoice || isGroupImage(image)),
  );

  return (
    <section className="step">
      <h2 tabIndex={-1}>Evidence log</h2>
      <p className="lede">
        The lines are in time order. Correct anything that was misread, set any missing dates, and uncheck a line to
        leave it out of the report.
      </p>
      <HideNote />
      {issues.map((image) => (
        <AccountResolution key={image.localId} image={image} anchor showFile />
      ))}
      {state.timelineLoading && <p role="status">Putting the messages in order…</p>}
      {state.timelineError && (
        <div className="warning" role="alert">
          <p>{state.timelineError}</p>
          <button type="button" className="button secondary" onClick={() => void refreshTimeline()}>
            Try again
          </button>
        </div>
      )}
      {timeline && (
        <>
          <SummaryBar timeline={timeline} refreshing={state.timelineRefreshing || state.timelinePending} />
          {timeline.needs_review > 0 && (
            <p className="hint">Lines that need a date are marked Needs review. Set the date beside them, or confirm that the date is unknown.</p>
          )}
          {timeline.duplicates_removed > 0 && (
            <p className="hint">
              Overlapping screenshots were folded together. Grey rows are marked with the line that was kept.
            </p>
          )}
          {reading && <p className="quiet">Some screenshots are still being read. The log updates when they finish.</p>}
          <AccountCards />
          {state.verifyKey && <VerifyPanel />}
          {timeline.entries.length === 0 && (
            <p>There are no messages in this log yet. Add a line on the upload step, or wait until a screenshot has been read.</p>
          )}
          {anyYearAssumed(timeline.entries) && (
            <p className="hint">{yearAssumptionNote(assumedYear(timeline.entries))} Check this.</p>
          )}
          <EvidenceTable />
          <ReportGate />
          <div className="actions">
            <button type="button" className="button" disabled={!gate.ready} onClick={() => dispatch({ type: "set-step", step: 3 })}>
              Continue to report
            </button>
          </div>
        </>
      )}
    </section>
  );
}
