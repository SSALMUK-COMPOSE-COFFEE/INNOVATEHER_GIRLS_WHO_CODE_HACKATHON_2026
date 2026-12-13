import { categoryLabel } from "../copy";
import { anyYearAssumed, assumedYear, formatStamp, yearAssumptionNote } from "../format";
import { fromLabel } from "../state/accounts";
import type { TimelineEntry } from "../types";
import { SensitiveText } from "./Sensitive";

function ReportWhen({ entry }: { entry: TimelineEntry }) {
  if (entry.timestamp_iso) return <>{formatStamp(entry.timestamp_iso)}</>;
  const raw = entry.timestamp_raw.trim();
  return (
    <div className="when">
      <p>Date not confirmed</p>
      {raw ? <p>{`Screenshot shows "${raw}"`}</p> : null}
    </div>
  );
}

export function ReportTable({ entries, hide, print = false }: { entries: TimelineEntry[]; hide: boolean; print?: boolean }) {
  if (entries.length === 0) return <p>No included lines in this table yet.</p>;
  const yearNote = anyYearAssumed(entries) ? `${yearAssumptionNote(assumedYear(entries))}${print ? "" : " Check this."}` : "";
  return (
    <div className="table-scroll">
      <table className="report-table">
        <caption className="sr-only">Evidence included in the report</caption>
        <colgroup>
          <col className="col-id" />
          <col className="col-when" />
          <col className="col-from" />
          <col className="col-message" />
          <col className="col-category" />
          <col className="col-severity" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col">Log ID</th>
            <th scope="col">Date and time</th>
            <th scope="col">From</th>
            <th scope="col">Message</th>
            <th scope="col">Category</th>
            <th scope="col">Severity</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) => (
            <tr key={entry.key}>
              <td data-label="Log ID">{entry.log_id}</td>
              <td data-label="Date and time">
                <ReportWhen entry={entry} />
              </td>
              <td data-label="From">{fromLabel(entry)}</td>
              <td data-label="Message" className="cell-message">
                <SensitiveText text={entry.text} hide={hide} label={`Message ${entry.log_id ?? "line"}`} />
              </td>
              <td data-label="Category">{categoryLabel(entry.category)}</td>
              <td data-label="Severity">{entry.severity}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {yearNote && <p className="year-note">{yearNote}</p>}
    </div>
  );
}
