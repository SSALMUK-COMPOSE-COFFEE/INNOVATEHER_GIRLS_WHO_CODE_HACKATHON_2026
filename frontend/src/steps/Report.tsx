import type { KeyboardEvent } from "react";
import { HideNote } from "../components/HideContent";
import { ReportGate } from "../components/ReportGate";
import { ReportTable } from "../components/ReportTable";
import { AutoTextarea, SensitiveTextarea } from "../components/Sensitive";
import { recipientLabel } from "../copy";
import { reportGate } from "../state/accounts";
import { reportRows, timelineSignature } from "../state/entries";
import { useReceipts } from "../state/store";
import type { Recipient } from "../types";

const RECIPIENTS: { id: Recipient; label: string }[] = [
  { id: "platform", label: "Platform report" },
  { id: "school_work", label: "School / workplace" },
  { id: "police", label: "Police summary" },
];

export function Report() {
  const { state, dispatch, draftReport } = useReceipts();
  const report = state.reports[state.recipient];
  const rows = state.timeline ? reportRows(state.timeline.entries) : [];
  const mismatched = Boolean(report && report.source !== timelineSignature(state.images, state.accountLinks));
  const gate = reportGate(state);
  const timelineBusy = state.timelinePending || state.timelineLoading || state.timelineRefreshing;
  const blocked = !gate.ready || timelineBusy;

  function onTabs(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const index = RECIPIENTS.findIndex((item) => item.id === state.recipient);
    const direction = event.key === "ArrowRight" ? 1 : -1;
    const next = RECIPIENTS[(index + direction + RECIPIENTS.length) % RECIPIENTS.length];
    if (next) dispatch({ type: "set-recipient", recipient: next.id });
  }

  return (
    <section className="step">
      <h2 tabIndex={-1}>Report</h2>
      <p className="lede">
        Choose who will read this, then draft a report from the lines you included. You can edit every section before
        you print.
      </p>
      <HideNote />
      <div className="tabs" role="tablist" aria-label="Report recipient" onKeyDown={onTabs}>
        {RECIPIENTS.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            id={`tab-${item.id}`}
            aria-selected={state.recipient === item.id}
            aria-controls="report-panel"
            className={state.recipient === item.id ? "tab is-selected" : "tab"}
            onClick={() => dispatch({ type: "set-recipient", recipient: item.id })}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div className="report-panel" role="tabpanel" id="report-panel" aria-labelledby={`tab-${state.recipient}`}>
        {timelineBusy && (
          <p className="quiet" role="status">
            Updating the log…
          </p>
        )}
        <ReportGate />
        <label className="field">
          <span>Anything you want to add (context, impact)</span>
          <AutoTextarea
            maxLength={1000}
            value={state.reporterNote}
            spellCheck
            onChange={(value) => dispatch({ type: "set-note", value })}
          />
        </label>
        <p className="quiet">Optional. It is sent with the draft and deleted when you close this tab.</p>
        <div className="actions">
          <button
            type="button"
            className="button"
            disabled={!state.timeline || state.reportLoading || blocked}
            onClick={() => void draftReport()}
          >
            {state.reportLoading ? "Drafting…" : "Draft report"}
          </button>
        </div>
        {state.reportError && (
          <p className="warning" role="alert">
            {state.reportError}
          </p>
        )}
        {!report && !state.reportLoading && (
          <p>When you are ready, draft a report. The evidence table below is built from your log, not from the draft.</p>
        )}
        {report && (
          <div className="narrative">
            {report.status === "fallback" && (
              <p className="warning" role="status">
                The AI draft was unavailable and a plain template was used.
              </p>
            )}
            {report.status === "ok" && report.model && <p className="quiet">Drafted with {report.model}.</p>}
            {report.citedIdsUnknown.length > 0 && (
              <p className="warning" role="status">
                This draft cites log IDs that are not in your evidence: {report.citedIdsUnknown.join(", ")}. Please check
                those lines before you use the report.
              </p>
            )}
            {report.attributionWarnings.length > 0 && (
              <div className="warning" role="status">
                <p>Check who said what before using this draft</p>
                <ul className="warning-list">
                  {report.attributionWarnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}
            {mismatched && (
              <p className="warning" role="status">
                The evidence log changed after this draft. Draft the report again so it matches the log.
              </p>
            )}
            <p className="quiet">For {recipientLabel(report.recipient)}</p>
            <label className="field">
              <span>Title</span>
              <AutoTextarea value={report.title} onChange={(value) => dispatch({ type: "patch-report", field: "title", value })} />
            </label>
            <div className="field">
              <span>Summary</span>
              <SensitiveTextarea
                hide={state.hideContent}
                label="Summary"
                rows={1}
                spellCheck
                value={report.summary}
                onChange={(value) => dispatch({ type: "patch-report", field: "summary", value })}
              />
            </div>
            <div className="field">
              <span>Pattern</span>
              <SensitiveTextarea
                hide={state.hideContent}
                label="Pattern"
                rows={1}
                spellCheck
                value={report.pattern}
                onChange={(value) => dispatch({ type: "patch-report", field: "pattern", value })}
              />
            </div>
            <div className="field">
              <span>Request</span>
              <SensitiveTextarea
                hide={state.hideContent}
                label="Request"
                rows={1}
                spellCheck
                value={report.request}
                onChange={(value) => dispatch({ type: "patch-report", field: "request", value })}
              />
            </div>
          </div>
        )}
        <h3 className="subhead">Evidence table</h3>
        <ReportTable entries={rows} hide={state.hideContent} />
        <label className="check appendix-check">
          <input
            type="checkbox"
            checked={state.attachAppendix}
            onChange={(event) => dispatch({ type: "set-appendix", value: event.target.checked })}
          />
          <span>Attach screenshots as appendix</span>
        </label>
        <div className="actions">
          <button
            type="button"
            className="button"
            disabled={!report || mismatched || state.reportLoading || blocked}
            onClick={() => window.print()}
          >
            Save as PDF
          </button>
          <p className="quiet">
            Print always shows the full text, even if Hide content is on. Your browser&apos;s print dialog can save this as a
            PDF.
          </p>
        </div>
      </div>
    </section>
  );
}
