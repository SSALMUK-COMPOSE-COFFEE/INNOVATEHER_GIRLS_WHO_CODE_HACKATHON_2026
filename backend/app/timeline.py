from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

from dateutil.parser import ParserError
from dateutil.parser import parse as parse_date

_RELATIVE = re.compile(
    r"(?i)\b(?:yesterday|today|tomorrow|"
    r"mon(?:day)?|tues(?:day)?|tue|wed(?:nesday)?|thu(?:rsday)?|thurs|thur|fri(?:day)?|"
    r"sat(?:urday)?|sun(?:day)?)\b"
)
_KO_RELATIVE = (
    "그저께",
    "내일모레",
    "월요일",
    "화요일",
    "수요일",
    "목요일",
    "금요일",
    "토요일",
    "일요일",
    "어제",
    "오늘",
    "내일",
    "그제",
    "모레",
)
_REFERENCE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_EN_REL_WORDS = (
    r"yesterday|today|monday|mon|tuesday|tues|tue|wednesday|wed|"
    r"thursday|thurs|thur|thu|friday|fri|saturday|sat|sunday|sun"
)
_KO_REL_WORDS = r"어제|오늘|월요일|화요일|수요일|목요일|금요일|토요일|일요일"
_EN_REL_STAMP = re.compile(
    rf"(?i)^\s*(?P<rel>{_EN_REL_WORDS})\.?\s*,?\s*(?:at\s+)?(?P<time>.+?)\s*$"
)
_KO_REL_STAMP = re.compile(rf"^\s*(?P<rel>{_KO_REL_WORDS})\s*,?\s*(?P<time>.+?)\s*$")
_EN_WEEKDAY = {
    "mon": 0,
    "monday": 0,
    "tue": 1,
    "tues": 1,
    "tuesday": 1,
    "wed": 2,
    "wednesday": 2,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "thursday": 3,
    "fri": 4,
    "friday": 4,
    "sat": 5,
    "saturday": 5,
    "sun": 6,
    "sunday": 6,
}
_KO_WEEKDAY = {
    "월요일": 0,
    "화요일": 1,
    "수요일": 2,
    "목요일": 3,
    "금요일": 4,
    "토요일": 5,
    "일요일": 6,
}
_MONTH = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
)
_HAS_DATE = re.compile(rf"(?i)(?:\b(?:{_MONTH})\b|\d{{4}}\s*[-/.]\s*\d{{1,2}}|\d{{1,2}}\s*월)")
_OVERRIDE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$")
_EXPLICIT_YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)|\d{4}\s*년")
_HAS_TIME = re.compile(r"(?i)\d{1,2}\s*:\s*\d{2}|\d{1,2}\s*[ap]\.?m\b|\d{1,2}\s*시")
_EN_TIME = re.compile(
    r"^\s*(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?(?::\d{2})?\s*(?P<ampm>[AaPp]\.?[Mm]\.?)?\s*$"
)
_KO_FULL = re.compile(
    r"^\s*(?:(?P<year>\d{4})\s*년\s*)?"
    r"(?P<month>\d{1,2})\s*월\s*(?P<day>\d{1,2})\s*일\s*(?:,\s*)?"
    r"(?:(?P<ampm>오전|오후)\s*)?"
    r"(?:"
    r"(?P<h1>\d{1,2})\s*시(?:\s*(?P<m1>\d{1,2})\s*분?)?"
    r"|(?P<h2>\d{1,2})\s*:\s*(?P<m2>\d{2})"
    r")?"
    r"\s*$"
)
_KO_TIME = re.compile(
    r"^\s*(?P<ampm>오전|오후)\s*"
    r"(?:"
    r"(?P<h1>\d{1,2})\s*시(?:\s*(?P<m1>\d{1,2})\s*분?)?"
    r"|(?P<h2>\d{1,2})\s*:\s*(?P<m2>\d{2})"
    r")"
    r"\s*$"
)
_WS = re.compile(r"\s+")


def _norm(value: Any) -> str:
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFC", text)
    return _WS.sub(" ", text).strip().casefold()


def _as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool) or value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_severity(value: Any) -> int:
    if isinstance(value, bool) or value is None:
        return 1
    try:
        return int(value)
    except (TypeError, ValueError):
        return 1


def _is_relative(text: str) -> bool:
    if _RELATIVE.search(text):
        return True
    return any(token in text for token in _KO_RELATIVE)


def _clock_hour(hour: int, ampm: str | None, korean: bool) -> int | None:
    if korean:
        if ampm == "오후":
            if hour == 12:
                return 12
            if 1 <= hour <= 11:
                return hour + 12
            return None
        if ampm == "오전":
            if hour == 12:
                return 0
            if 0 <= hour <= 11:
                return hour
            return None
        if 0 <= hour <= 23:
            return hour
        return None
    if ampm:
        flag = ampm.replace(".", "").casefold()
        if flag == "pm":
            if hour == 12:
                return 12
            if 1 <= hour <= 11:
                return hour + 12
            return None
        if flag == "am":
            if hour == 12:
                return 0
            if 1 <= hour <= 11:
                return hour
            return None
        return None
    if 0 <= hour <= 23:
        return hour
    return None


def _pair(hour: int, minute: int, ampm: str | None, korean: bool) -> tuple[int, int] | None:
    if minute < 0 or minute > 59:
        return None
    converted = _clock_hour(hour, ampm, korean)
    if converted is None:
        return None
    return converted, minute


def _groups_clock(match: re.Match[str], ampm: str | None, korean: bool) -> tuple[int, int] | None:
    if match.group("h1") is not None:
        minute = match.group("m1")
        return _pair(int(match.group("h1")), int(minute) if minute is not None else 0, ampm, korean)
    if match.group("h2") is not None:
        return _pair(int(match.group("h2")), int(match.group("m2")), ampm, korean)
    return None


def _parse_override(value: str) -> datetime | None:
    match = _OVERRIDE.fullmatch(value.strip())
    if match is None:
        return None
    year, month, day, hour, minute = (int(part) for part in match.groups())
    try:
        return datetime(year, month, day, hour, minute)
    except ValueError:
        return None


def _parse_korean_full(text: str) -> tuple[datetime, bool] | None:
    match = _KO_FULL.fullmatch(text)
    if match is None:
        return None
    explicit = match.group("year") is not None
    year = int(match.group("year")) if explicit else 2000
    month = int(match.group("month"))
    day = int(match.group("day"))
    ampm = match.group("ampm")
    if match.group("h1") is None and match.group("h2") is None:
        if ampm:
            return None
        hour, minute = 0, 0
    else:
        clock = _groups_clock(match, ampm, True)
        if clock is None:
            return None
        hour, minute = clock
    try:
        return datetime(year, month, day, hour, minute), explicit
    except ValueError:
        return None


def _parse_korean_time(text: str) -> tuple[int, int] | None:
    match = _KO_TIME.fullmatch(text)
    if match is None:
        return None
    return _groups_clock(match, match.group("ampm"), True)


def _parse_english_time(text: str) -> tuple[int, int] | None:
    match = _EN_TIME.fullmatch(text)
    if match is None:
        return None
    minute = match.group("minute")
    return _pair(int(match.group("hour")), int(minute) if minute is not None else 0, match.group("ampm"), False)


def _parse_english_datetime(text: str) -> tuple[datetime, bool] | None:
    if _HAS_DATE.search(text) is None:
        return None
    explicit = _EXPLICIT_YEAR.search(text) is not None
    try:
        parsed = parse_date(text, default=datetime(2000, 1, 1), fuzzy=False, ignoretz=True)
    except (ParserError, ValueError, OverflowError, TypeError):
        return None
    if not isinstance(parsed, datetime):
        return None
    return parsed.replace(tzinfo=None, microsecond=0), explicit


def _classify(text: str) -> tuple[str, Any, bool]:
    korean = _parse_korean_full(text)
    if korean is not None:
        return "datetime", korean[0], korean[1]
    if _KO_FULL.fullmatch(text) is not None:
        return "invalid", None, False
    korean_time = _parse_korean_time(text)
    if korean_time is not None:
        return "time", korean_time, False
    if _KO_TIME.fullmatch(text) is not None:
        return "invalid", None, False
    english_time = _parse_english_time(text)
    if english_time is not None:
        return "time", english_time, False
    if _EN_TIME.fullmatch(text) is not None:
        return "invalid", None, False
    parsed = _parse_english_datetime(text)
    if parsed is None:
        return "invalid", None, False
    return "datetime", parsed[0], parsed[1]


def _echo_reference(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _parse_reference(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    match = _REFERENCE.fullmatch(value)
    if match is None:
        return None
    year, month, day = (int(part) for part in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _relative_day(token: str, anchor: date) -> date | None:
    if token == "오늘":
        return anchor
    if token == "어제":
        return anchor - timedelta(days=1)
    folded = token.casefold()
    if folded == "today":
        return anchor
    if folded == "yesterday":
        return anchor - timedelta(days=1)
    weekday = _EN_WEEKDAY.get(folded)
    if weekday is None:
        weekday = _KO_WEEKDAY.get(token)
    if weekday is None:
        return None
    delta = (anchor.weekday() - weekday) % 7
    if delta == 0:
        delta = 7
    return anchor - timedelta(days=delta)


def _parse_relative(text: str, anchor: date) -> datetime | None:
    match = _EN_REL_STAMP.fullmatch(text)
    korean = False
    if match is None:
        match = _KO_REL_STAMP.fullmatch(text)
        korean = match is not None
    if match is None:
        return None
    day = _relative_day(match.group("rel"), anchor)
    if day is None:
        return None
    clock = _parse_korean_time(match.group("time")) if korean else _parse_english_time(match.group("time"))
    if clock is None:
        return None
    hour, minute = clock
    return datetime(day.year, day.month, day.day, hour, minute)


def _with_year(value: datetime, year: int) -> datetime | None:
    try:
        return value.replace(year=year)
    except ValueError:
        return None


def _infer_year(value: datetime, reference: date | None, default_year: int) -> datetime:
    if reference is None:
        shifted = _with_year(value, default_year)
        if shifted is not None:
            return shifted
        for delta in range(1, 8):
            shifted = _with_year(value, default_year - delta)
            if shifted is not None:
                return shifted
        return value
    same = _with_year(value, reference.year)
    if same is not None and same.date() <= reference:
        return same
    for delta in range(1, 8):
        shifted = _with_year(value, reference.year - delta)
        if shifted is not None and shifted.date() <= reference:
            return shifted
    if same is not None:
        return same
    return value


def _resolve(
    entry: dict[str, Any],
    default_year: int,
    prev: datetime | None,
    prev_year_assumed: bool,
) -> tuple[datetime | None, bool, bool, bool]:
    override = entry.get("timestamp_override")
    if isinstance(override, str) and override.strip():
        parsed = _parse_override(override)
        if parsed is None:
            return None, False, True, False
        return parsed, False, False, False
    raw = entry.get("timestamp_raw")
    if not isinstance(raw, str):
        raw = "" if raw is None else str(raw)
    text = raw.strip()
    if not text:
        if prev is None:
            return None, False, True, False
        return prev, True, False, prev_year_assumed
    if _is_relative(text):
        anchor = _parse_reference(entry.get("reference_date"))
        if anchor is not None:
            parsed = _parse_relative(text, anchor)
            if parsed is not None:
                return parsed, True, False, False
        return None, False, True, False
    kind, value, explicit_year = _classify(text)
    if kind == "datetime":
        if _HAS_TIME.search(text) is None:
            return None, False, True, False
        if explicit_year:
            return value, False, False, False
        reference = _parse_reference(entry.get("reference_date"))
        return _infer_year(value, reference, default_year), False, False, reference is None
    if kind == "time":
        if prev is None:
            return None, False, True, False
        hour, minute = value
        return prev.replace(hour=hour, minute=minute, second=0, microsecond=0), True, False, prev_year_assumed
    return None, False, True, False


def _iso(value: datetime) -> str:
    return f"{value.year:04d}-{value.month:02d}-{value.day:02d}T{value.hour:02d}:{value.minute:02d}"


def _is_me(sender: Any) -> bool:
    return _norm(sender) == "me"


def _role(sender: Any) -> str:
    return "me" if _is_me(sender) else "other"


def _image_key(entry: dict[str, Any]) -> str:
    image_id = entry.get("image_id")
    return "" if image_id is None else str(image_id)


def _account_name(entry: dict[str, Any]) -> str:
    account = entry.get("account")
    return "" if account is None else str(account)


def _linked_to(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()


def build_timeline(default_year: int, entries: list[dict[str, Any]]) -> dict[str, Any]:
    items = [dict(entry) for entry in entries]
    for order, entry in enumerate(items):
        entry["reference_date"] = _echo_reference(entry.get("reference_date"))
        entry["_order"] = order
    groups: dict[str, list[int]] = {}
    for index, entry in enumerate(items):
        image_id = entry.get("image_id")
        key = "" if image_id is None else str(image_id)
        groups.setdefault(key, []).append(index)
    for indexes in groups.values():
        indexes.sort(key=lambda index: (_as_int(items[index].get("message_index")), index))
        prev: datetime | None = None
        prev_year_assumed = False
        for index in indexes:
            resolved, inferred, review, year_assumed = _resolve(
                items[index], default_year, prev, prev_year_assumed
            )
            items[index]["_iso"] = _iso(resolved) if resolved is not None else None
            items[index]["_inferred"] = inferred
            items[index]["_review"] = review
            items[index]["_year_assumed"] = year_assumed
            prev = resolved
            prev_year_assumed = year_assumed if resolved is not None else False
    ordered = sorted(
        items,
        key=lambda entry: (
            entry["_iso"] is None,
            entry["_iso"] or "",
            _as_int(entry.get("image_index")),
            _as_int(entry.get("message_index")),
            entry["_order"],
        ),
    )
    kept: dict[tuple[str, str, str, str], list[str]] = {}
    seen_in_image: dict[tuple[str, tuple[str, str, str, str]], int] = {}
    outputs: list[dict[str, Any]] = []
    sequence = 0
    for entry in ordered:
        iso = entry.pop("_iso")
        inferred = entry.pop("_inferred")
        review = entry.pop("_review")
        year_assumed = bool(entry.pop("_year_assumed"))
        entry.pop("_order", None)
        include = bool(entry.get("include", True))
        entry["include"] = include
        entry["linked_to"] = _linked_to(entry.get("linked_to"))
        entry["timestamp_iso"] = iso
        entry["timestamp_inferred"] = inferred
        entry["year_assumed"] = year_assumed
        entry["needs_review"] = review
        entry["log_id"] = None
        entry["duplicate_of"] = None
        if not include:
            outputs.append(entry)
            continue
        image_key = _image_key(entry)
        if not iso or image_key == "manual":
            sequence += 1
            entry["log_id"] = f"R-{sequence:03d}"
            outputs.append(entry)
            continue
        dup_key = (_norm(entry.get("account")), _role(entry.get("sender")), _norm(entry.get("text")), iso)
        occurrence = seen_in_image.get((image_key, dup_key), 0)
        seen_in_image[(image_key, dup_key)] = occurrence + 1
        prior = kept.setdefault(dup_key, [])
        if occurrence < len(prior):
            entry["duplicate_of"] = prior[occurrence]
        else:
            sequence += 1
            log_id = f"R-{sequence:03d}"
            entry["log_id"] = log_id
            prior.append(log_id)
        outputs.append(entry)
    buckets: dict[str, dict[str, Any]] = {}
    for entry in outputs:
        if not entry["include"] or entry["duplicate_of"] or _is_me(entry.get("sender")):
            continue
        account = _account_name(entry)
        severity = _as_severity(entry.get("severity"))
        bucket = buckets.get(account)
        if bucket is None:
            bucket = {
                "account": account,
                "platform": "" if entry.get("platform") is None else str(entry.get("platform")),
                "count": 0,
                "first": None,
                "last": None,
                "categories": {},
                "max_severity": severity,
                "linked_to": "",
            }
            buckets[account] = bucket
        bucket["count"] += 1
        category = entry.get("category") or "none"
        if not isinstance(category, str):
            category = str(category)
        bucket["categories"][category] = bucket["categories"].get(category, 0) + 1
        if severity > bucket["max_severity"]:
            bucket["max_severity"] = severity
        iso = entry["timestamp_iso"]
        if iso:
            if bucket["first"] is None or iso < bucket["first"]:
                bucket["first"] = iso
            if bucket["last"] is None or iso > bucket["last"]:
                bucket["last"] = iso
    links: dict[str, str] = {}
    for entry in outputs:
        account = _account_name(entry)
        if links.get(account):
            continue
        linked = entry["linked_to"]
        if linked:
            links[account] = linked
    for bucket in buckets.values():
        bucket["linked_to"] = links.get(bucket["account"], "")
    total = sum(1 for entry in outputs if entry["log_id"])
    duplicates_removed = sum(1 for entry in outputs if entry["duplicate_of"])
    needs_review = sum(
        1 for entry in outputs if entry["include"] and not entry["duplicate_of"] and entry["needs_review"]
    )
    accounts = sorted(buckets.values(), key=lambda bucket: (-bucket["count"], bucket["account"]))
    return {
        "entries": outputs,
        "accounts": accounts,
        "total": total,
        "duplicates_removed": duplicates_removed,
        "needs_review": needs_review,
    }
