import json

import httpx
import pytest

from app.prompts import REPORT_PROMPT_VERSION, REPORT_STYLES, REPORT_SYSTEM
from app.report import attribution_warnings, build_report
from app.timeline import build_timeline
from tests.fakes import completion, install_transport, payload
from tests.test_timeline import entry


def rows():
    return [
        {
            "log_id": "R-001",
            "timestamp_iso": "2026-12-02T22:02",
            "timestamp_raw": "Dec 2, 10:02 PM",
            "account": "mike.r",
            "sender": "them",
            "text": "go away",
            "category": "insult",
            "severity": 2,
            "include": True,
            "duplicate_of": None,
        },
        {
            "log_id": "R-002",
            "timestamp_iso": "2026-12-02T22:09",
            "account": "mike.r",
            "sender": "them",
            "text": "I'll find you",
            "category": "threat",
            "severity": 5,
            "include": True,
            "duplicate_of": None,
        },
        {
            "log_id": None,
            "include": False,
            "duplicate_of": None,
            "account": "mike.r",
            "sender": "them",
            "text": "skip me",
            "category": "threat",
            "severity": 5,
        },
        {
            "log_id": None,
            "include": True,
            "duplicate_of": "R-001",
            "account": "mike.r",
            "sender": "them",
            "text": "go away",
            "category": "insult",
            "severity": 5,
        },
    ]


def test_unknown_cited_ids(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        if payload(request)["model"] == "first-model":
            return completion(json.dumps({"title": "T"}))
        return completion(
            json.dumps(
                {
                    "title": "Harassment report",
                    "summary": "See [R-999] and [R-001].",
                    "pattern": "Again R-999.",
                    "request": "Please record this.",
                }
            )
        )

    install_transport(monkeypatch, handler, models="first-model,second-model")
    result = build_report("police", rows())
    assert result["status"] == "ok"
    assert result["recipient"] == "police"
    assert result["model"] == "second-model"
    assert result["title"] == "Harassment report"
    assert result["cited_ids_unknown"] == ["R-999"]
    sent = seen[-1]
    assert sent["messages"][0]["content"] == REPORT_SYSTEM
    text = sent["messages"][1]["content"][0]["text"]
    assert REPORT_STYLES["police"] in text
    assert "I'll find you" in text
    assert "go away" in text
    assert "skip me" not in text
    assert '"date_time": "2026-12-02T22:02"' in text
    assert '"from": "mike.r"' in text
    assert '"to": "me"' in text
    assert "Dec 2, 10:02 PM" not in text
    assert "timestamp_raw" not in text
    assert result["attribution_warnings"] == []
    assert sent["max_tokens"] == 4000
    assert all(part.get("type") != "image_url" for part in sent["messages"][1]["content"])


def test_fallback_template_when_models_fail(monkeypatch):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="sk-test-not-real http://openrouter.ai/api/v1 down")

    install_transport(monkeypatch, handler, models="first-model,second-model")
    result = build_report("school_work", rows())
    assert result["status"] == "fallback"
    assert result["model"] is None
    assert result["recipient"] == "school_work"
    blob = " ".join(result[key] for key in ("title", "summary", "pattern", "request"))
    assert "2 messages" in result["summary"]
    assert result["attribution_warnings"] == []
    assert "2026-12-02T22:02" in blob
    assert "2026-12-02T22:09" in blob
    assert "threat" in blob
    assert "I'll find you" in blob
    assert "R-002" in blob
    assert "skip me" not in blob
    assert "meeting" in result["request"]
    assert result["cited_ids_unknown"] == []
    encoded = json.dumps(result)
    assert "sk-test-not-real" not in encoded
    assert "http://" not in encoded
    assert "openrouter.ai" not in encoded


def _report_json(title="Report", summary="S", pattern="P", request="R"):
    return completion(json.dumps({"title": title, "summary": summary, "pattern": pattern, "request": request}))


def _user_text(seen):
    return seen[-1]["messages"][1]["content"][0]["text"]


def _mixed_accounts():
    return build_timeline(
        2026,
        [
            entry(
                image_id="shot-lucas",
                image_index=0,
                message_index=0,
                account="xx.lucas.xx",
                sender="them",
                text="answer me",
                timestamp_raw="Dec 2, 10:02 PM",
                linked_to="",
            ),
            entry(
                image_id="shot-lucas",
                image_index=0,
                message_index=1,
                account="xx.lucas.xx",
                sender="me",
                text="stop",
                timestamp_raw="Dec 2, 10:05 PM",
                linked_to="",
            ),
            entry(
                image_id="shot-mike",
                image_index=1,
                message_index=0,
                account="mike.r",
                sender="them",
                text="I know where you live",
                timestamp_raw="Yesterday 9:14 PM",
                linked_to="",
            ),
        ],
    )


def test_report_prompt_rules():
    assert REPORT_PROMPT_VERSION == "report-v4"
    for phrase in (
        "Cite each ID in its own brackets.",
        'exactly as in "from"',
        "Never attribute a message to a different account.",
        "do not say, imply, or suggest that they are the same person",
        '"I believe"',
        '"I have identified"',
        "not as proven fact",
        "A category is an automatic label, not a proven fact.",
        "Never state a date for a row whose date is not confirmed.",
    ):
        assert phrase in REPORT_SYSTEM


def test_lucas_messages_are_not_filed_under_mike(monkeypatch):
    timeline = _mixed_accounts()
    lucas = next(item for item in timeline["entries"] if item["text"] == "answer me")
    mine = next(item for item in timeline["entries"] if item["text"] == "stop")
    mike = next(item for item in timeline["entries"] if item["text"] == "I know where you live")
    assert lucas["account"] == "xx.lucas.xx"
    assert mike["account"] == "mike.r"
    assert lucas["log_id"] != mike["log_id"]
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return _report_json(
            summary=f"mike.r sent this [{lucas['log_id']}].",
            pattern="These accounts are the same person.",
            request="Please record this.",
        )

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report("police", timeline["entries"])
    text = _user_text(seen)
    assert '"from": "xx.lucas.xx"' in text
    assert '"from": "mike.r"' in text
    assert '"from": "me"' in text
    assert '"to": "xx.lucas.xx"' in text
    assert '"from": "them"' not in text
    assert "Yesterday" not in text
    assert "date not confirmed" in text
    assert f'"date_time": "{lucas["timestamp_iso"]}"' in text
    assert "I have NOT confirmed that these accounts belong to the same person." in text
    lucas_line = next(line for line in text.splitlines() if line.startswith("- xx.lucas.xx:"))
    mike_line = next(line for line in text.splitlines() if line.startswith("- mike.r:"))
    assert lucas["log_id"] in lucas_line
    assert mine["log_id"] not in lucas_line
    assert "1 message from this account" in lucas_line
    assert mike["log_id"] in mike_line
    assert "date not confirmed" in mike_line
    assert result["attribution_warnings"] == [
        f"[{lucas['log_id']}] is from xx.lucas.xx, but that account is not named in the same sentence.",
        "The report suggests these accounts are the same person, but that link was not confirmed.",
    ]


def test_confirmed_link_still_names_the_real_account(monkeypatch):
    timeline = _mixed_accounts()
    for item in timeline["entries"]:
        if item["account"] == "xx.lucas.xx":
            item["linked_to"] = "mike.r"
    lucas = next(item for item in timeline["entries"] if item["text"] == "answer me")
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return _report_json(
            summary=f"mike.r sent this [{lucas['log_id']}]. They are the same person.",
        )

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report("police", timeline["entries"])
    text = _user_text(seen)
    assert "I confirmed this is the same person as mike.r." in text
    assert "I have NOT confirmed that these accounts belong to the same person." not in text
    assert result["attribution_warnings"] == [
        f"[{lucas['log_id']}] is from xx.lucas.xx, but that account is not named in the same sentence.",
    ]


def test_fallback_lists_each_account_and_hides_raw_dates(monkeypatch):
    timeline = _mixed_accounts()

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="down")

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report("police", timeline["entries"])
    assert result["status"] == "fallback"
    blob = " ".join(result[key] for key in ("title", "summary", "pattern", "request"))
    assert "Yesterday" not in blob
    assert "date not confirmed" in blob
    assert "stop" not in blob
    assert "xx.lucas.xx: 1 message" in result["summary"]
    assert "mike.r: 1 message" in result["summary"]
    pattern = result["pattern"]
    assert pattern.index("xx.lucas.xx") < pattern.index("answer me") < pattern.index("mike.r")
    assert pattern.index("mike.r") < pattern.index("I know where you live")
    for phrase in ("same person", "same individual", "same user", "alternate account", "another account of"):
        assert phrase not in blob.casefold()
    assert result["attribution_warnings"] == []

    for item in timeline["entries"]:
        if item["account"] == "xx.lucas.xx":
            item["linked_to"] = "mike.r"
    linked = build_report("police", timeline["entries"])
    assert "I believe xx.lucas.xx is the same person as mike.r." in linked["summary"]
    assert "stop" not in linked["pattern"]
    assert linked["attribution_warnings"] == []


def test_account_names_match_as_whole_tokens(monkeypatch):
    entries = [
        {
            "log_id": "R-001",
            "timestamp_iso": "2026-12-02T22:02",
            "account": "mike",
            "sender": "them",
            "text": "from the short name",
            "category": "threat",
            "severity": 3,
            "include": True,
            "duplicate_of": None,
        },
        {
            "log_id": "R-002",
            "timestamp_iso": "2026-12-02T22:09",
            "account": "mike.r",
            "sender": "them",
            "text": "from the dotted name",
            "category": "threat",
            "severity": 4,
            "include": True,
            "duplicate_of": None,
        },
    ]

    def handler(_request: httpx.Request) -> httpx.Response:
        return _report_json(summary="mike.r sent [R-001].")

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report("police", entries)
    assert result["attribution_warnings"] == [
        "[R-001] is from mike, but that account is not named in the same sentence.",
    ]


def test_dotted_names_stay_in_one_sentence(monkeypatch):
    entries = [
        {
            "log_id": "R-001",
            "timestamp_iso": "2026-12-02T22:02",
            "account": "mike.r",
            "sender": "them",
            "text": "owned by dotted",
            "category": "insult",
            "severity": 2,
            "include": True,
            "duplicate_of": None,
        },
        {
            "log_id": "R-002",
            "timestamp_iso": "2026-12-02T22:09",
            "account": "xx.lucas.xx",
            "sender": "them",
            "text": "owned by lucas",
            "category": "threat",
            "severity": 5,
            "include": True,
            "duplicate_of": None,
        },
        {
            "log_id": "R-003",
            "timestamp_iso": "2026-12-02T22:15",
            "account": "mike.r",
            "sender": "me",
            "text": "my reply",
            "category": "none",
            "severity": 1,
            "include": True,
            "duplicate_of": None,
        },
    ]
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return _report_json(
            summary="Blame mike.r for [R-002]. Mike.R sent [R-001] and I wrote [R-003].",
            pattern="mike.r sent [R-001]. xx.lucas.xx sent [R-002].",
        )

    install_transport(monkeypatch, handler, models="report-model")
    wrong = build_report("police", entries)
    assert wrong["attribution_warnings"] == [
        "[R-002] is from xx.lucas.xx, but that account is not named in the same sentence.",
    ]
    text = _user_text(seen)
    assert "my reply" in text
    assert '"from": "me"' in text


@pytest.mark.parametrize(
    "wording",
    ["same person", "Same Individual", "same user", "alternate account", "another account of mine"],
)
def test_unconfirmed_same_person_wording_warns_once(monkeypatch, wording):
    entries = [
        {
            "log_id": "R-001",
            "timestamp_iso": "2026-12-02T22:02",
            "account": "mike.r",
            "sender": "them",
            "text": "one",
            "category": "insult",
            "severity": 2,
            "include": True,
            "duplicate_of": None,
        },
        {
            "log_id": "R-002",
            "timestamp_iso": "2026-12-02T22:09",
            "account": "xx.lucas.xx",
            "sender": "them",
            "text": "two",
            "category": "threat",
            "severity": 4,
            "include": True,
            "duplicate_of": None,
        },
    ]

    def handler(_request: httpx.Request) -> httpx.Response:
        return _report_json(
            summary=f"Contact continued. It was the {wording} again.",
            pattern=f"Still the {wording}.",
        )

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report("police", entries)
    assert result["attribution_warnings"] == [
        "The report suggests these accounts are the same person, but that link was not confirmed.",
    ]


def test_one_account_can_say_same_person_without_a_warning(monkeypatch):
    def handler(_request: httpx.Request) -> httpx.Response:
        return _report_json(summary="mike.r is the same person in every message [R-001].")

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report("police", rows())
    assert result["attribution_warnings"] == []


def test_repeated_misattribution_is_one_warning(monkeypatch):
    entries = [
        {
            "log_id": "R-001",
            "timestamp_iso": "2026-12-02T22:02",
            "account": "mike.r",
            "sender": "them",
            "text": "one",
            "category": "insult",
            "severity": 2,
            "include": True,
            "duplicate_of": None,
        },
        {
            "log_id": "R-002",
            "timestamp_iso": "2026-12-02T22:09",
            "account": "xx.lucas.xx",
            "sender": "them",
            "text": "two",
            "category": "threat",
            "severity": 5,
            "include": True,
            "duplicate_of": None,
        },
    ]

    def handler(_request: httpx.Request) -> httpx.Response:
        return _report_json(
            summary="mike.r sent [R-002].",
            pattern="mike.r sent [R-002] again.",
        )

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report("police", entries)
    assert result["attribution_warnings"] == [
        "[R-002] is from xx.lucas.xx, but that account is not named in the same sentence.",
    ]


def test_evidence_braces_stay_literal(monkeypatch):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(payload(request))
        return _report_json()

    install_transport(monkeypatch, handler, models="report-model")
    result = build_report(
        "platform",
        [
            {
                "log_id": "R-001",
                "timestamp_iso": "2026-12-02T22:02",
                "account": "mike.r",
                "sender": "them",
                "text": "keep {rows} and {style}",
                "category": "insult",
                "severity": 2,
                "include": True,
                "duplicate_of": None,
            }
        ],
    )
    assert result["status"] == "ok"
    text = _user_text(seen)
    assert "keep {rows} and {style}" in text
    assert '{"title":""' in text


def test_punctuation_inside_a_quote_does_not_hide_misattribution():
    records = [
        {"log_id": "R-001", "from": "mike.r", "account": "mike.r", "linked_to": "", "date_time": "x", "text": "still there? answer me!"},
        {"log_id": "R-002", "from": "xx.lucas.xx", "account": "xx.lucas.xx", "linked_to": "", "date_time": "x", "text": "still there? answer me!"},
    ]
    text = 'mike.r wrote "still there? answer me!" [R-002].'
    assert attribution_warnings([text], records) == [
        "[R-002] is from xx.lucas.xx, but that account is not named in the same sentence."
    ]


def _dated(log_id, when, text):
    return {"log_id": log_id, "from": "a.demo", "account": "a.demo", "linked_to": "", "date_time": when, "text": text}


def test_quotes_and_dates_are_checked_against_their_rows():
    records = [
        _dated("R-001", "2026-12-06T21:14", "made a new account. just for you"),
        _dated("R-002", "2026-12-09T22:22", "i'll be outside"),
        _dated("R-003", "date not confirmed", "hello"),
    ]
    bad = 'On December 6, 2026, a.demo wrote "made a new account. just for you" [R-001] and "i\'ll be outside" [R-002].'
    assert attribution_warnings([bad], records) == [
        "[R-002] is dated 2026-12-09, but its sentence gives another date."
    ]
    assert attribution_warnings([bad.replace("December 6, 2026", "2026-12-06")], records) == [
        "[R-002] is dated 2026-12-09, but its sentence gives another date."
    ]
    span = 'Between December 6, 2026 and December 9, 2026, a.demo wrote [R-001] [R-002].'
    assert attribution_warnings([span], records) == []
    assert attribution_warnings(['a.demo wrote "i will hurt you" [R-002].'], records) == [
        "The quote before [R-002] does not match the text of that line."
    ]
    assert attribution_warnings(["On 2026-12-09 a.demo wrote [R-003]."], records) == [
        "[R-003] has no confirmed date, but its sentence gives one."
    ]


def test_flagged_draft_is_corrected_once(monkeypatch):
    bodies = []
    drafts = ["On 2026-11-01 mike.r wrote [R-001].", "mike.r wrote [R-001]."]

    def handler(request):
        bodies.append(payload(request))
        return _report_json(pattern=drafts[min(len(bodies), 2) - 1])

    install_transport(monkeypatch, handler, models="report-model")
    built = build_timeline(2026, [entry(timestamp_raw="Dec 2, 10:02 PM", text="hello")])
    result = build_report("police", built["entries"])
    assert len(bodies) == 2
    assert "[R-001] is dated 2026-12-02" in bodies[1]["messages"][-1]["content"][0]["text"]
    assert result["pattern"] == drafts[1]
    assert result["attribution_warnings"] == []
