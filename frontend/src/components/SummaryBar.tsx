import type { TimelineResponse } from "../types";

export function SummaryBar({ timeline, refreshing }: { timeline: TimelineResponse; refreshing: boolean }) {
  return (
    <div>
      <dl className="summary">
        <div>
          <dt>Entries</dt>
          <dd>{timeline.total}</dd>
        </div>
        <div>
          <dt>Accounts</dt>
          <dd>{timeline.accounts.length}</dd>
        </div>
        <div>
          <dt>Duplicates removed</dt>
          <dd>{timeline.duplicates_removed}</dd>
        </div>
        <div className={timeline.needs_review > 0 ? "is-alert" : undefined}>
          <dt>Needs review</dt>
          <dd>{timeline.needs_review}</dd>
        </div>
      </dl>
      {refreshing && (
        <p className="quiet" role="status">
          Updating the log…
        </p>
      )}
    </div>
  );
}
