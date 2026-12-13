import { useState } from "react";
import { DISCLAIMER, recipientLabel } from "../copy";
import { formatGenerated } from "../format";
import { noAccountLink, printAccountLine, printAccounts, reportGate } from "../state/accounts";
import { reportRows, timelineSignature } from "../state/entries";
import { useReceipts } from "../state/store";
import type { ImageItem } from "../state/types";
import { ReportTable } from "./ReportTable";

function AppendixFigure({ image, ids }: { image: ImageItem; ids: string[] }) {
  const [narrow, setNarrow] = useState(false);
  const caption = ids.length > 0 ? `${image.fileName} · ${ids.join(", ")}` : image.fileName;
  return (
    <figure className={narrow ? "appendix-shot is-narrow" : "appendix-shot"}>
      <figcaption>{caption}</figcaption>
      <img
        src={image.previewUrl ?? ""}
        alt={caption}
        onLoad={(event) => {
          const img = event.currentTarget;
          setNarrow(img.naturalWidth > 0 && img.naturalWidth <= img.naturalHeight * 1.8);
        }}
      />
    </figure>
  );
}

export function PrintReport() {
  const { state } = useReceipts();
  if (state.step !== 3 || !state.timeline) return null;
  const report = state.reports[state.recipient];
  const gate = reportGate(state);
  const mismatched = Boolean(report && report.source !== timelineSignature(state.images, state.accountLinks));
  const busy = state.timelinePending || state.timelineLoading || state.timelineRefreshing;
  const rows = reportRows(state.timeline.entries);
  if (!gate.ready || !report || mismatched || busy) {
    return (
      <article className="print-root">
        <p>This report is not ready to print. Resolve the accounts and dates on screen first.</p>
      </article>
    );
  }
  const accounts = printAccounts(rows);
  const shots = state.images
    .filter((image) => image.previewUrl && image.messages.some((message) => message.include && message.text.trim()))
    .slice()
    .sort((a, b) => a.order - b.order);

  return (
    <article className="print-root">
      <header>
        <h1>Evidence report - prepared with Receipts</h1>
        <p>Recipient: {recipientLabel(state.recipient)}</p>
        <p>Generated: {formatGenerated(new Date())}</p>
      </header>
      <section>
        <h2>{report.title}</h2>
        <h3>Summary</h3>
        <p className="prose">{report.summary}</p>
        <h3>Pattern</h3>
        <p className="prose">{report.pattern}</p>
        <h3>Request</h3>
        <p className="prose">{report.request}</p>
      </section>
      <section>
        <h2>Evidence</h2>
        {accounts.length > 0 && (
          <>
            <h3>Accounts</h3>
            <ul className="print-accounts">
              {accounts.map((item) => (
                <li key={item.account}>{printAccountLine(item)}</li>
              ))}
            </ul>
            {noAccountLink(accounts) && <p>No link between these accounts has been confirmed.</p>}
          </>
        )}
        <ReportTable entries={rows} hide={false} print />
        <p className="year-note">Category and severity are software suggestions that the reporter can edit.</p>
      </section>
      <footer className="print-footer">
        <p>{DISCLAIMER}</p>
      </footer>
      {state.attachAppendix && (
        <section>
          <h2>Appendix</h2>
          {shots.length === 0 && <p>No screenshots were attached.</p>}
          <div className="appendix-list">
            {shots.map((image) => {
              const ids = rows
                .filter((entry) => entry.image_id === image.imageId && entry.image_index === image.order)
                .map((entry) => entry.log_id)
                .filter((id): id is string => Boolean(id));
              return <AppendixFigure key={image.localId} image={image} ids={ids} />;
            })}
          </div>
        </section>
      )}
    </article>
  );
}
