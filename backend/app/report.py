from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from typing import Any

from llmclient import system_message, text_part, user_message

from app.llm import run_chain
from app.prompts import REPORT_PROMPT_VERSION, REPORT_STYLES, REPORT_SYSTEM, REPORT_TASK

_CITE = re.compile(r"R-\d{3}(?!\d)")
_QUOTED = re.compile(r'"[^"]*"|“[^”]*”')
_QUOTE_CITE = re.compile(r'["“]([^"“”]+)["”][\s,.]*\[(R-\d{3})\]')
_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})")
_DATE_WORDS = re.compile(
    r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,\s*(\d{4})"
)
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_NAME_DOT = re.compile(r"(?<=\w)\.(?=\w)")
_SLOT = re.compile(r"\{(style|accounts|rows|note)\}")
_SAME_PERSON = re.compile(
    r"(?i)\bsame person\b|\bsame individual\b|\bsame user\b|\balternate account\b|\banother account of\b"
)
_SECTIONS = ("title", "summary", "pattern", "request")
_MODEL_FIELDS = ("log_id", "date_time", "from", "to", "text", "category", "severity")
_UNCONFIRMED = "date not confirmed"
_UNLINKED = "I have NOT confirmed that these accounts belong to the same person."
_LINK_WARNING = "The report suggests these accounts are the same person, but that link was not confirmed."
_TITLES = {
    "platform": "Request to review harassment",
    "school_work": "Report of harassment affecting school or work",
    "police": "Report of harassment",
}
_REQUESTS = {
    "platform": "Please review the account and remove the harassing content.",
    "school_work": "I request a meeting and ask what supportive or interim measures are available.",
    "police": "I ask that this report be recorded. I have kept the original screenshots.",
}


def _included(entry: dict[str, Any]) -> bool:
    if entry.get("include", True) is False:
        return False
    if entry.get("duplicate_of"):
        return False
    return bool(entry.get("log_id"))


def dates_need_confirmation(entries: list[dict[str, Any]]) -> bool:
    for entry in entries:
        if not _included(entry):
            continue
        iso = entry.get("timestamp_iso")
        if not isinstance(iso, str) or not iso.strip():
            return True
    return False


def _severity(value: Any) -> int:
    if isinstance(value, bool) or value is None:
        return 1
    try:
        return int(value)
    except (TypeError, ValueError):
        return 1


def _is_me(sender: Any) -> bool:
    text = "" if sender is None else str(sender)
    text = unicodedata.normalize("NFC", text)
    return " ".join(text.split()).casefold() == "me"


def _account_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def _linked_to(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def _date_time(entry: dict[str, Any]) -> str:
    iso = entry.get("timestamp_iso")
    if isinstance(iso, str) and iso.strip():
        return iso.strip()
    return _UNCONFIRMED


def _records(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for entry in entries:
        if not _included(entry):
            continue
        account = _account_text(entry.get("account"))
        if _is_me(entry.get("sender")):
            speaker, listener = "me", account
        else:
            speaker, listener = account, "me"
        text = entry.get("text")
        records.append(
            {
                "log_id": entry.get("log_id"),
                "date_time": _date_time(entry),
                "from": speaker,
                "to": listener,
                "text": "" if text is None else str(text),
                "category": entry.get("category") or "none",
                "severity": entry.get("severity") if entry.get("severity") is not None else 1,
                "account": account,
                "linked_to": _linked_to(entry.get("linked_to")),
            }
        )
    return records


def _model_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: row[key] for key in _MODEL_FIELDS} for row in records]


def _account_facts(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    order: list[str] = []
    grouped: dict[str, dict[str, Any]] = {}
    for row in records:
        name = row["account"]
        bucket = grouped.get(name)
        if bucket is None:
            bucket = {
                "name": name,
                "count": 0,
                "ids": [],
                "first": None,
                "last": None,
                "linked_to": "",
                "rows": [],
                "categories": {},
            }
            grouped[name] = bucket
            order.append(name)
        if row["linked_to"] and not bucket["linked_to"]:
            bucket["linked_to"] = row["linked_to"]
        if row["from"] == "me":
            continue
        bucket["count"] += 1
        if isinstance(row.get("log_id"), str):
            bucket["ids"].append(row["log_id"])
        bucket["rows"].append(row)
        stamp = row["date_time"]
        if stamp != _UNCONFIRMED:
            if bucket["first"] is None or stamp < bucket["first"]:
                bucket["first"] = stamp
            if bucket["last"] is None or stamp > bucket["last"]:
                bucket["last"] = stamp
        category = str(row.get("category") or "none")
        bucket["categories"][category] = bucket["categories"].get(category, 0) + 1
    return [grouped[name] for name in order]


def _confirmed_link(facts: list[dict[str, Any]]) -> bool:
    return any(item["linked_to"] for item in facts)


def _link_sentence(item: dict[str, Any], facts: list[dict[str, Any]]) -> str:
    if item["linked_to"]:
        return f'I confirmed this is the same person as {item["linked_to"]}.'
    incoming = [
        other["name"]
        for other in facts
        if other["linked_to"] and other["linked_to"].casefold() == str(item["name"]).casefold()
    ]
    if incoming:
        return f'I confirmed {", ".join(incoming)} is the same person as this account.'
    return "I have not confirmed that this is the same person as another account."


def _accounts_block(records: list[dict[str, Any]]) -> str:
    facts = _account_facts(records)
    if not facts:
        return "none"
    lines: list[str] = []
    for item in facts:
        ids = ", ".join(item["ids"]) if item["ids"] else "none"
        first = item["first"] or _UNCONFIRMED
        last = item["last"] or _UNCONFIRMED
        lines.append(
            f'- {item["name"]}: {_count_label(item["count"])} from this account ({ids}). '
            f"First confirmed date: {first}. Last confirmed date: {last}. "
            f"{_link_sentence(item, facts)}"
        )
    block = "\n".join(lines)
    named = [item for item in facts if item["name"]]
    if len(named) >= 2 and not _confirmed_link(facts):
        block += f"\n{_UNLINKED}"
    return block


def _fill(template: str, values: dict[str, str]) -> str:
    return _SLOT.sub(lambda match: values[match.group(1)], template)


def _prompt(recipient: str, records: list[dict[str, Any]], note: str = "") -> list[dict[str, Any]]:
    task = _fill(
        REPORT_TASK,
        {
            "style": REPORT_STYLES[recipient],
            "accounts": _accounts_block(records),
            "rows": json.dumps(_model_rows(records), ensure_ascii=False),
            "note": json.dumps(note.strip()[:1000], ensure_ascii=False),
        },
    )
    return [system_message(REPORT_SYSTEM), user_message(text_part(task))]


def _valid_report(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    return all(isinstance(data.get(key), str) for key in _SECTIONS)


def _known_ids(entries: list[dict[str, Any]]) -> set[str]:
    return {entry["log_id"] for entry in entries if isinstance(entry.get("log_id"), str) and entry.get("log_id")}


def cited_ids_unknown(sections: list[str], known: set[str]) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for text in sections:
        for match in _CITE.findall(text or ""):
            if match not in known and match not in seen:
                seen.add(match)
                found.append(match)
    return found


def _sentences(text: str) -> list[str]:
    if not text or not str(text).strip():
        return []
    protected = _NAME_DOT.sub("\uE000", str(text))
    protected = _QUOTED.sub(lambda match: re.sub(r"[.!?]", " ", match.group()), protected)
    sentences: list[str] = []
    for part in re.split(r"[.!?]+", protected):
        cleaned = part.replace("\uE000", ".").strip()
        if cleaned:
            sentences.append(cleaned)
    return sentences


def _mentions(text: str, name: str) -> bool:
    if not name:
        return False
    pattern = rf"(?<![\w.]){re.escape(name)}(?![\w.])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _dates(text: str) -> list[date]:
    parts = [tuple(int(value) for value in match) for match in _DATE_ISO.findall(text)]
    parts += [(int(year), _MONTHS.index(month.lower()) + 1, int(day)) for month, day, year in _DATE_WORDS.findall(text)]
    found: list[date] = []
    for year, month, day in parts:
        try:
            found.append(date(year, month, day))
        except ValueError:
            continue
    return found


def _plain(text: str) -> str:
    folded = unicodedata.normalize("NFC", text).replace("’", "'").replace("‘", "'")
    return " ".join(folded.split()).casefold().strip(" .,!?…")


def _known_names(facts: list[dict[str, Any]]) -> list[str]:
    names: list[str] = []
    for item in facts:
        name = item["name"]
        if name and name not in names:
            names.append(name)
    return names


def attribution_warnings(sections: list[str], records: list[dict[str, Any]]) -> list[str]:
    facts = _account_facts(records)
    known = _known_names(facts)
    by_id = {row["log_id"]: row for row in records if isinstance(row.get("log_id"), str)}
    found: list[str] = []
    seen: set[str] = set()

    def add(text: str) -> None:
        if text not in seen:
            seen.add(text)
            found.append(text)

    for section in sections:
        for quote, log_id in _QUOTE_CITE.findall(section or ""):
            row = by_id.get(log_id)
            if row is not None and _plain(quote) not in _plain(row["text"]):
                add(f"The quote before [{log_id}] does not match the text of that line.")
        for sentence in _sentences(section):
            stated = _dates(_QUOTED.sub(" ", sentence))
            for log_id in _CITE.findall(sentence):
                row = by_id.get(log_id)
                if row is None or not stated:
                    continue
                actual = _dates(row["date_time"])
                if not actual:
                    add(f"[{log_id}] has no confirmed date, but its sentence gives one.")
                elif not min(stated) <= actual[0] <= max(stated):
                    add(f"[{log_id}] is dated {actual[0].isoformat()}, but its sentence gives another date.")
            if not any(_mentions(sentence, name) for name in known):
                continue
            cited: list[str] = []
            for log_id in _CITE.findall(sentence):
                if log_id not in cited:
                    cited.append(log_id)
            for log_id in cited:
                row = by_id.get(log_id)
                if row is None:
                    continue
                speaker = row["from"]
                if not isinstance(speaker, str) or not speaker or speaker.casefold() == "me":
                    continue
                if _mentions(sentence, speaker):
                    continue
                add(f"[{log_id}] is from {speaker}, but that account is not named in the same sentence.")
    if len(known) >= 2 and not _confirmed_link(facts):
        blob = "\n".join(section or "" for section in sections)
        if _SAME_PERSON.search(blob):
            add(_LINK_WARNING)
    return found


def _span(item: dict[str, Any]) -> str:
    first = item["first"]
    last = item["last"]
    if first and last and first != last:
        return f"from {first} to {last}"
    if first:
        return f"on {first}"
    return _UNCONFIRMED


def _count_label(count: int) -> str:
    if count == 1:
        return "1 message"
    return f"{count} messages"


def _fallback(recipient: str, records: list[dict[str, Any]]) -> dict[str, str]:
    facts = _account_facts(records)
    summary_bits: list[str] = []
    pattern_bits: list[str] = []
    categories: dict[str, int] = {}
    for item in facts:
        summary_bits.append(f'{item["name"]}: {_count_label(item["count"])}, {_span(item)}.')
        if item["linked_to"]:
            summary_bits.append(f'I believe {item["name"]} is the same person as {item["linked_to"]}.')
        quotes: list[str] = []
        ranked = sorted(
            item["rows"],
            key=lambda row: (-_severity(row.get("severity")), str(row.get("log_id"))),
        )
        for row in ranked[:5]:
            quotes.append(f'[{row["log_id"]}] "{row["text"]}" ({row["date_time"]})')
        quoted = " ".join(quotes) if quotes else "none"
        pattern_bits.append(f'{item["name"]}: {quoted}.')
        for name, number in item["categories"].items():
            categories[name] = categories.get(name, 0) + number
    summary = " ".join(summary_bits) if summary_bits else "I am reporting 0 messages."
    ranked_categories = sorted(categories.items(), key=lambda item: (-item[1], item[0]))
    top = ", ".join(f"{name} ({number})" for name, number in ranked_categories[:3])
    pattern = " ".join(pattern_bits) if pattern_bits else "The log has no messages from other accounts."
    if top:
        pattern = f"{pattern} Categories, which are automatic labels: {top}."
    return {
        "title": _TITLES[recipient],
        "summary": summary,
        "pattern": pattern,
        "request": _REQUESTS[recipient],
    }


def _problems(parsed: dict[str, Any], records: list[dict[str, Any]], known: set[str]) -> tuple[list[str], list[str]]:
    texts = [parsed[key] for key in _SECTIONS]
    return cited_ids_unknown(texts, known), attribution_warnings(texts, records)


def _corrected(
    messages: list[dict[str, Any]], parsed: dict[str, Any], unknown: list[str], warnings: list[str]
) -> list[dict[str, Any]]:
    notes = [f"[{log_id}] is not in the evidence rows." for log_id in unknown] + warnings
    listed = "\n".join(f"- {note}" for note in notes)
    draft = json.dumps({key: parsed[key] for key in _SECTIONS}, ensure_ascii=False)
    request = (
        f"Your previous draft:\n{draft}\n\nA check against the evidence rows found these errors:\n{listed}\n\n"
        "Return the full corrected draft in the same JSON format. Fix only these errors. "
        "For a date error, move that message into its own sentence that states its own date."
    )
    return [*messages, user_message(text_part(request))]


def build_report(
    recipient: str, entries: list[dict[str, Any]], note: str = "", use_model: bool = True
) -> dict[str, Any]:
    records = _records(entries)
    known = _known_ids(entries)
    messages = _prompt(recipient, records, note)
    parsed, info = None, None
    if use_model:
        parsed, info = run_chain(messages, "report", REPORT_PROMPT_VERSION, _valid_report)
    if parsed is None:
        sections = _fallback(recipient, records)
        status, model = "fallback", None
        unknown, warnings = _problems(sections, records, known)
    else:
        sections, status, model = parsed, "ok", info
        unknown, warnings = _problems(parsed, records, known)
        if unknown or warnings:
            retry, retry_model = run_chain(
                _corrected(messages, parsed, unknown, warnings), "report", REPORT_PROMPT_VERSION, _valid_report
            )
            if retry is not None:
                retry_unknown, retry_warnings = _problems(retry, records, known)
                if len(retry_unknown) + len(retry_warnings) < len(unknown) + len(warnings):
                    sections, model, unknown, warnings = retry, retry_model, retry_unknown, retry_warnings
    return {
        "recipient": recipient,
        "status": status,
        "model": model,
        **{key: sections[key] for key in _SECTIONS},
        "cited_ids_unknown": unknown,
        "attribution_warnings": warnings,
    }
