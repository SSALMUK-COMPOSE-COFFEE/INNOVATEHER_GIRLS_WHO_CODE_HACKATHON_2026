import { chipLabel } from "../copy";
import { formatStamp, plural } from "../format";
import { accountHeading, linkFor, sameAccount, samePersonLine } from "../state/accounts";
import { groupByAccount } from "../state/entries";
import { useReceipts } from "../state/store";

export function AccountCards() {
  const { state, dispatch } = useReceipts();
  if (!state.timeline) return null;
  const groups = groupByAccount(state.timeline);
  if (groups.length === 0) {
    if (state.timeline.entries.length === 0) return null;
    return (
      <p className="quiet">
        Account cards count messages from the other person. Lines you sent are still in the table.
      </p>
    );
  }
  return (
    <div className="account-grid">
      {groups.map((group) => {
        const summary = state.timeline?.accounts.find((item) => item.account === group.account);
        const chips = Object.entries(summary?.categories ?? {}).sort((a, b) => b[1] - a[1]);
        const firstIso = summary?.first ?? group.entries.find((entry) => entry.timestamp_iso)?.timestamp_iso ?? null;
        const lastIso = summary?.last ?? null;
        const first = firstIso ? formatStamp(firstIso) : "Date needed";
        const last = lastIso ? formatStamp(lastIso) : first;
        const range = first === last ? first : `${first} to ${last}`;
        const fromThem = summary?.count ?? group.entries.filter((entry) => entry.sender.toLowerCase() !== "me" && entry.include && !entry.duplicate_of).length;
        const link = linkFor(group.account, state.accountLinks);
        const included = group.entries.some((entry) => entry.include);
        const others = groups
          .map((item) => item.account)
          .filter((name) => name.trim() && !sameAccount(name, group.account));
        const choices = [...others];
        if (link && !choices.some((name) => sameAccount(name, link))) choices.push(link);
        const selected = choices.find((name) => sameAccount(name, link)) ?? "";
        return (
          <article key={group.account || "unconfirmed"} className="account-card">
            <h3>{accountHeading(group.account)}</h3>
            {group.platform && <p className="quiet">{group.platform}</p>}
            <p>{plural(fromThem, "message from them", "messages from them")}</p>
            <p>{range}</p>
            {summary && <p>Highest severity {summary.max_severity}</p>}
            {link && <p>{samePersonLine(link)}</p>}
            {chips.length > 0 && (
              <ul className="chips">
                {chips.map(([category, count]) => (
                  <li key={category}>
                    {chipLabel(category)} {count}
                  </li>
                ))}
              </ul>
            )}
            {groups.length >= 2 && group.account.trim() && (
              <label className="field">
                <span>Same person as...</span>
                <select
                  value={selected}
                  onChange={(event) =>
                    dispatch({ type: "set-account-link", account: group.account, linkedTo: event.target.value })
                  }
                >
                  <option value="">Not confirmed</option>
                  {choices.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {group.entries.length > 0 && (
              <button
                type="button"
                className="button secondary"
                onClick={() => dispatch({ type: "set-account-include", account: group.account, include: !included })}
              >
                {included ? "Leave this account out" : "Include this account"}
              </button>
            )}
          </article>
        );
      })}
    </div>
  );
}
