import { useId } from "react";
import {
  CONFIRM_NAME_TEXT,
  MANUAL_ACCOUNT_TEXT,
  UNCONFIRMED_TEXT,
  conflictText,
  decisionText,
  groupConflictText,
  groupNote,
  isGroupImage,
  linkFor,
  namesEqual,
  samePersonLine,
} from "../state/accounts";
import { useReceipts } from "../state/store";
import type { AccountChoice, ImageItem } from "../state/types";

export function AccountResolution({
  image,
  showFile = false,
  anchor = false,
}: {
  image: ImageItem;
  showFile?: boolean;
  anchor?: boolean;
}) {
  const { state, dispatch } = useReceipts();
  const inputId = useId();
  const shown = image.readNames[0] ?? "";
  const typed = image.typedAccount.trim();
  const decision = image.accountConfirmed ? decisionText(image) : "";
  const singleConflict =
    image.status !== "reading" &&
    image.readNames.length === 1 &&
    !image.accountConfirmed &&
    Boolean(typed) &&
    !namesEqual(typed, shown);
  const groupConflict =
    image.status !== "reading" &&
    isGroupImage(image) &&
    Boolean(typed) &&
    !image.readNames.some((name) => namesEqual(name, typed)) &&
    !image.accountConfirmed;
  const needsHandConfirm =
    image.status !== "reading" && image.readNames.length === 1 && !image.accountConfirmed && !namesEqual(image.account, shown);
  const needsUnconfirmedConfirm =
    image.status !== "reading" && image.kind !== "manual" && image.readNames.length === 0 && !image.accountConfirmed;
  const link = linkFor(image.account, state.accountLinks);

  function resolve(choice: Exclude<AccountChoice, "">) {
    dispatch({ type: "resolve-account", localId: image.localId, choice });
  }

  function reset() {
    dispatch({ type: "reset-account-choice", localId: image.localId });
  }

  return (
    <section
      className={anchor ? "account-issue" : "account-resolution"}
      id={anchor ? `account-issue-${image.localId}` : undefined}
      tabIndex={anchor ? -1 : undefined}
    >
      {showFile && <p className="quiet">{image.fileName}</p>}
      {image.status === "reading" && (
        <label className="field" htmlFor={inputId}>
          <span>Reported account</span>
          <input id={inputId} value={image.typedAccount} disabled readOnly autoComplete="off" />
        </label>
      )}
      {image.status !== "reading" && isGroupImage(image) && <p className="hint">{groupNote(image.readNames)}</p>}
      {groupConflict && (
        <div className="warning" role="alert">
          <p>{groupConflictText(typed, image.readNames)}</p>
          <div className="choice-row">
            <button type="button" className="button" onClick={() => resolve("group")}>
              Keep the names as shown
            </button>
          </div>
        </div>
      )}
      {singleConflict && (
        <div className="warning" role="alert">
          <p>{conflictText(typed, shown)}</p>
          <div className="choice-row">
            <button type="button" className="button" onClick={() => resolve("shown")}>
              {`File under "${shown}" (as shown)`}
            </button>
            <button type="button" className="button secondary" onClick={() => resolve("misread")}>
              {`File under "${typed}" (the AI misread the name)`}
            </button>
            <button type="button" className="button secondary" onClick={() => resolve("linked")}>
              Same person, two accounts
            </button>
          </div>
        </div>
      )}
      {needsUnconfirmedConfirm && (
        <div className="warning" role="alert">
          <p>{UNCONFIRMED_TEXT}</p>
          {typed && (
            <div className="choice-row">
              <button type="button" className="button secondary" onClick={() => resolve("typed")}>
                {`This is "${typed}"`}
              </button>
            </div>
          )}
        </div>
      )}
      {needsHandConfirm && !singleConflict && (
        <p className="warning" role="alert">
          {CONFIRM_NAME_TEXT}
        </p>
      )}
      {needsHandConfirm && singleConflict && <p className="warning">{CONFIRM_NAME_TEXT}</p>}
      {image.kind === "manual" && image.status !== "reading" && !image.account.trim() && (
        <p className="warning" role="alert">
          {MANUAL_ACCOUNT_TEXT}
        </p>
      )}
      {decision && (
        <p className="decision">
          {decision}{" "}
          <button type="button" className="text-button" onClick={reset}>
            Change
          </button>
        </p>
      )}
      {link && image.accountChoice !== "linked" && image.status !== "reading" && <p>{samePersonLine(link)}</p>}
      {image.status !== "reading" && !isGroupImage(image) && !(anchor && decision) && (
        <label className="field" htmlFor={inputId}>
          <span>Reported account</span>
          <input
            id={inputId}
            value={image.account}
            autoComplete="off"
            placeholder="Username at the top of the chat"
            onChange={(event) => dispatch({ type: "patch-image", localId: image.localId, account: event.target.value })}
          />
        </label>
      )}
      {(needsHandConfirm || needsUnconfirmedConfirm) && (
        <button type="button" className="button" disabled={!image.account.trim()} onClick={() => resolve("confirmed")}>
          Confirm
        </button>
      )}
    </section>
  );
}
