import pytest

from app.timeline import build_timeline


def entry(**overrides):
    base = {
        "key": "k",
        "image_id": "img",
        "image_index": 0,
        "message_index": 0,
        "account": "mike.r",
        "platform": "Chat app",
        "timestamp_raw": "",
        "timestamp_override": None,
        "sender": "them",
        "text": "hello",
        "category": "threat",
        "severity": 3,
        "include": True,
    }
    base.update(overrides)
    return base


def by_text(result):
    return {item["text"]: item for item in result["entries"]}


def test_parse_absolute_formats():
    samples = [
        ("Dec 2, 10:02 PM", "2026-12-02T22:02"),
        ("2026-12-02 22:02", "2026-12-02T22:02"),
        ("12월 2일 오후 10:02", "2026-12-02T22:02"),
    ]
    result = build_timeline(
        2026,
        [
            entry(image_id=f"i{index}", image_index=index, timestamp_raw=raw, text=f"m{index}", key=str(index))
            for index, (raw, _iso) in enumerate(samples)
        ],
    )
    for item, (_raw, iso) in zip(result["entries"], samples, strict=True):
        assert item["timestamp_iso"] == iso
        assert item["timestamp_inferred"] is False
        assert item["needs_review"] is False
    shifted = build_timeline(2024, [entry(timestamp_raw="Dec 2, 10:02 PM")])
    assert shifted["entries"][0]["timestamp_iso"] == "2024-12-02T22:02"


def test_time_only_inherits_within_screenshot():
    result = build_timeline(
        2026,
        [
            entry(message_index=1, timestamp_raw="10:09 PM", text="second"),
            entry(message_index=0, timestamp_raw="Dec 2, 10:02 PM", text="first"),
            entry(message_index=2, timestamp_raw="", text="blank"),
            entry(message_index=3, timestamp_raw="오후 10:20", text="evening"),
            entry(message_index=4, timestamp_raw="오전 8:05", text="morning"),
            entry(image_id="other", image_index=1, timestamp_raw="10:09 PM", text="orphan"),
        ],
    )
    found = by_text(result)
    assert found["first"]["timestamp_iso"] == "2026-12-02T22:02"
    assert found["first"]["timestamp_inferred"] is False
    assert found["second"]["timestamp_iso"] == "2026-12-02T22:09"
    assert found["second"]["timestamp_inferred"] is True
    assert found["second"]["needs_review"] is False
    assert found["blank"]["timestamp_iso"] == "2026-12-02T22:09"
    assert found["blank"]["timestamp_inferred"] is True
    assert found["evening"]["timestamp_iso"] == "2026-12-02T22:20"
    assert found["evening"]["timestamp_inferred"] is True
    assert found["morning"]["timestamp_iso"] == "2026-12-02T08:05"
    assert found["morning"]["timestamp_inferred"] is True
    assert found["orphan"]["timestamp_iso"] is None
    assert found["orphan"]["needs_review"] is True
    assert found["orphan"]["timestamp_inferred"] is False
    assert result["entries"][-1]["text"] == "orphan"


def test_relative_needs_review():
    result = build_timeline(2026, [entry(timestamp_raw="Yesterday 9:14 PM", text="later")])
    item = result["entries"][0]
    assert item["timestamp_iso"] is None
    assert item["needs_review"] is True
    assert item["timestamp_inferred"] is False
    assert item["reference_date"] is None
    assert result["needs_review"] == 1
    assert item["log_id"] == "R-001"


@pytest.mark.parametrize(
    ("raw", "reference", "iso"),
    [
        ("Today 12:02 AM", "2026-12-11", "2026-12-11T00:02"),
        ("Today 12:02 PM", "2026-12-11", "2026-12-11T12:02"),
        ("Today 00:05", "2026-12-11", "2026-12-11T00:05"),
        ("Yesterday 9:14 PM", "2026-12-11", "2026-12-10T21:14"),
        ("오늘 오전 12:02", "2026-12-11", "2026-12-11T00:02"),
        ("오늘 오전 12시 02분", "2026-12-11", "2026-12-11T00:02"),
        ("어제 오후 9:14", "2026-12-11", "2026-12-10T21:14"),
        ("어제 오후 9시 14분", "2026-12-11", "2026-12-10T21:14"),
        ("어제 오후 12:00", "2026-12-11", "2026-12-10T12:00"),
        ("Mon 3:10 PM", "2026-12-11", "2026-12-07T15:10"),
        ("Monday 3:10 PM", "2026-12-11", "2026-12-07T15:10"),
        ("Mon 15:10", "2026-12-11", "2026-12-07T15:10"),
        ("월요일 오후 3:10", "2026-12-11", "2026-12-07T15:10"),
        ("Tue 3:10 PM", "2026-12-11", "2026-12-08T15:10"),
        ("Tues 3:10 PM", "2026-12-11", "2026-12-08T15:10"),
        ("화요일 오후 3시 10분", "2026-12-11", "2026-12-08T15:10"),
        ("Wed 3:10 PM", "2026-12-11", "2026-12-09T15:10"),
        ("수요일 오후 3:10", "2026-12-11", "2026-12-09T15:10"),
        ("Thu 3:10 PM", "2026-12-11", "2026-12-10T15:10"),
        ("Thur 3:10 PM", "2026-12-11", "2026-12-10T15:10"),
        ("목요일 오후 3:10", "2026-12-11", "2026-12-10T15:10"),
        ("Fri 3:10 PM", "2026-12-11", "2026-12-04T15:10"),
        ("금요일 오전 9:00", "2026-12-11", "2026-12-04T09:00"),
        ("Sat 15:10", "2026-12-11", "2026-12-05T15:10"),
        ("토요일 오후 3:10", "2026-12-11", "2026-12-05T15:10"),
        ("Sun 1:00 PM", "2026-12-11", "2026-12-06T13:00"),
        ("일요일 오전 8:05", "2026-12-11", "2026-12-06T08:05"),
        ("Mon 3:10 PM", "2026-12-07", "2026-11-30T15:10"),
        ("일요일 오후 1:00", "2026-12-06", "2026-11-29T13:00"),
    ],
)
def test_relative_with_reference_date(raw, reference, iso):
    result = build_timeline(2026, [entry(timestamp_raw=raw, reference_date=reference, text="line")])
    item = result["entries"][0]
    assert item["timestamp_iso"] == iso
    assert item["timestamp_inferred"] is True
    assert item["needs_review"] is False
    assert item["reference_date"] == reference
    assert item["log_id"] == "R-001"
    assert result["needs_review"] == 0


def test_relative_reference_date_feeds_later_rows():
    result = build_timeline(
        2026,
        [
            entry(message_index=1, timestamp_raw="10:02 PM", reference_date="2026-12-11", text="second"),
            entry(message_index=0, timestamp_raw="Yesterday 9:14 PM", reference_date="2026-12-11", text="first"),
            entry(message_index=2, timestamp_raw="", reference_date="2026-12-11", text="blank"),
            entry(message_index=3, timestamp_raw="오전 8:05", reference_date="2026-12-11", text="morning"),
            entry(message_index=4, timestamp_raw="Today 12:02 AM", reference_date="2026-12-11", text="today"),
            entry(message_index=5, timestamp_raw="12:15 AM", reference_date="2026-12-11", text="after"),
            entry(image_id="other", image_index=1, timestamp_raw="10:02 PM", text="other"),
        ],
    )
    found = by_text(result)
    assert found["first"]["timestamp_iso"] == "2026-12-10T21:14"
    assert found["first"]["timestamp_inferred"] is True
    assert found["first"]["needs_review"] is False
    assert found["second"]["timestamp_iso"] == "2026-12-10T22:02"
    assert found["second"]["timestamp_inferred"] is True
    assert found["second"]["needs_review"] is False
    assert found["blank"]["timestamp_iso"] == "2026-12-10T22:02"
    assert found["blank"]["timestamp_inferred"] is True
    assert found["morning"]["timestamp_iso"] == "2026-12-10T08:05"
    assert found["morning"]["timestamp_inferred"] is True
    assert found["today"]["timestamp_iso"] == "2026-12-11T00:02"
    assert found["today"]["timestamp_inferred"] is True
    assert found["after"]["timestamp_iso"] == "2026-12-11T00:15"
    assert found["after"]["timestamp_inferred"] is True
    assert found["after"]["needs_review"] is False
    assert found["other"]["timestamp_iso"] is None
    assert found["other"]["needs_review"] is True
    assert found["other"]["reference_date"] is None


def test_reference_date_missing_or_invalid_does_not_resolve():
    for reference in (None, ""):
        result = build_timeline(2026, [entry(timestamp_raw="어제 오후 9:14", reference_date=reference, text="later")])
        item = result["entries"][0]
        assert item["timestamp_iso"] is None
        assert item["needs_review"] is True
        assert item["timestamp_inferred"] is False
        assert item["reference_date"] is None
    invalid = build_timeline(2026, [entry(timestamp_raw="Today 12:02 AM", reference_date="2026-02-31")])
    skipped = invalid["entries"][0]
    assert skipped["timestamp_iso"] is None
    assert skipped["needs_review"] is True
    assert skipped["reference_date"] == "2026-02-31"
    tomorrow = build_timeline(2026, [entry(timestamp_raw="Tomorrow 9:14 PM", reference_date="2026-12-11")])
    assert tomorrow["entries"][0]["timestamp_iso"] is None
    assert tomorrow["entries"][0]["needs_review"] is True
    assert tomorrow["entries"][0]["reference_date"] == "2026-12-11"
    time_only = build_timeline(2026, [entry(timestamp_raw="10:02 PM", reference_date="2026-12-11")])
    assert time_only["entries"][0]["timestamp_iso"] is None
    assert time_only["entries"][0]["needs_review"] is True
    assert time_only["entries"][0]["timestamp_inferred"] is False


def test_reference_date_echo_and_absolute_unchanged():
    padded = build_timeline(2026, [entry(timestamp_raw="Today 1:00 PM", reference_date=" 2026-12-11 ")])
    assert padded["entries"][0]["reference_date"] == "2026-12-11"
    assert padded["entries"][0]["timestamp_iso"] == "2026-12-11T13:00"
    result = build_timeline(
        2026,
        [
            entry(timestamp_raw="Dec 2, 10:02 PM", reference_date="2026-12-11", text="absolute"),
            entry(
                message_index=1,
                timestamp_raw="Yesterday 9:14 PM",
                reference_date="2026-12-11",
                timestamp_override="2026-12-03T09:14",
                text="forced",
            ),
        ],
    )
    found = by_text(result)
    assert found["absolute"]["timestamp_iso"] == "2026-12-02T22:02"
    assert found["absolute"]["timestamp_inferred"] is False
    assert found["absolute"]["needs_review"] is False
    assert found["absolute"]["reference_date"] == "2026-12-11"
    assert found["forced"]["timestamp_iso"] == "2026-12-03T09:14"
    assert found["forced"]["timestamp_inferred"] is False
    assert found["forced"]["needs_review"] is False
    assert found["forced"]["reference_date"] == "2026-12-11"


def test_override_wins():
    result = build_timeline(
        2026,
        [entry(timestamp_raw="Yesterday 9:14 PM", timestamp_override="2026-12-03T09:14")],
    )
    item = result["entries"][0]
    assert item["timestamp_iso"] == "2026-12-03T09:14"
    assert item["needs_review"] is False
    assert item["timestamp_inferred"] is False
    assert result["needs_review"] == 0


def test_dedupe_across_screenshots():
    result = build_timeline(
        2026,
        [
            entry(image_id="a", image_index=0, message_index=0, timestamp_raw="Dec 2, 10:02 PM", text="Go   away"),
            entry(image_id="a", image_index=0, message_index=1, timestamp_raw="Dec 2, 10:09 PM", text="next"),
            entry(image_id="b", image_index=1, message_index=0, timestamp_raw="Dec 2, 10:02 PM", text="go away"),
            entry(image_id="b", image_index=1, message_index=1, timestamp_raw="Dec 2, 10:15 PM", text="later"),
        ],
    )
    kept = next(item for item in result["entries"] if item["image_id"] == "a" and item["message_index"] == 0)
    duplicate = next(item for item in result["entries"] if item["image_id"] == "b" and item["message_index"] == 0)
    assert kept["log_id"] == "R-001"
    assert kept["text"] == "Go   away"
    assert kept["duplicate_of"] is None
    assert duplicate["log_id"] is None
    assert duplicate["duplicate_of"] == "R-001"
    assert [item["log_id"] for item in result["entries"]] == ["R-001", None, "R-002", "R-003"]
    assert result["total"] == 3
    assert result["duplicates_removed"] == 1
    assert result["accounts"][0]["count"] == 3


def test_dedupe_nfc_and_case():
    result = build_timeline(
        2026,
        [
            entry(image_id="a", image_index=0, text="cafe\u0301", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="b", image_index=1, text="café", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="c", image_index=2, text="Café", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    assert result["total"] == 1
    assert result["duplicates_removed"] == 2
    assert result["entries"][0]["log_id"] == "R-001"


def test_include_false_sort_nulls_and_log_ids():
    result = build_timeline(
        2026,
        [
            entry(
                image_index=1,
                message_index=0,
                timestamp_raw="Dec 2, 9:00 PM",
                text="hidden",
                include=False,
                severity=5,
            ),
            entry(image_index=3, message_index=0, timestamp_raw="Dec 2, 10:02 PM", text="kept"),
            entry(image_index=0, message_index=0, timestamp_raw="Yesterday 9:14 PM", text="unsure"),
        ],
    )
    assert [item["log_id"] for item in result["entries"]] == [None, "R-001", "R-002"]
    assert result["entries"][0]["include"] is False
    assert result["entries"][0]["text"] == "hidden"
    assert result["entries"][-1]["text"] == "unsure"
    assert result["entries"][-1]["timestamp_iso"] is None
    assert result["entries"][-1]["needs_review"] is True
    assert result["total"] == 2
    assert result["duplicates_removed"] == 0
    assert result["needs_review"] == 1
    assert result["accounts"][0]["count"] == 2
    assert result["accounts"][0]["first"] == "2026-12-02T22:02"
    assert result["accounts"][0]["last"] == "2026-12-02T22:02"


def test_account_stats_exclude_me():
    result = build_timeline(
        2026,
        [
            entry(message_index=0, timestamp_raw="Dec 2, 10:02 PM", text="a", category="threat", severity=4),
            entry(
                message_index=1,
                timestamp_raw="Dec 2, 10:30 PM",
                text="stop",
                sender="me",
                category="none",
                severity=5,
            ),
            entry(message_index=2, timestamp_raw="Dec 2, 10:09 PM", text="c", category="insult", severity=2),
            entry(message_index=3, timestamp_raw="Dec 2, 10:15 PM", text="d", category="threat", severity=5),
            entry(
                image_id="dup",
                image_index=1,
                message_index=0,
                timestamp_raw="Dec 2, 10:02 PM",
                text="a",
                category="threat",
                severity=4,
            ),
            entry(
                image_id="skip",
                image_index=1,
                message_index=1,
                timestamp_raw="Dec 2, 10:40 PM",
                text="e",
                category="threat",
                severity=5,
                include=False,
            ),
            entry(
                account="zoe",
                image_id="z",
                image_index=2,
                timestamp_raw="Dec 2, 11:00 PM",
                text="f",
                category="stalking",
                severity=3,
                platform="Mail",
            ),
        ],
    )
    assert result["total"] == 5
    assert result["duplicates_removed"] == 1
    assert [item["account"] for item in result["accounts"]] == ["mike.r", "zoe"]
    mike = result["accounts"][0]
    assert mike["platform"] == "Chat app"
    assert mike["count"] == 3
    assert mike["first"] == "2026-12-02T22:02"
    assert mike["last"] == "2026-12-02T22:15"
    assert mike["categories"] == {"threat": 2, "insult": 1}
    assert mike["max_severity"] == 5
    assert result["accounts"][1]["count"] == 1
    assert result["accounts"][1]["categories"] == {"stalking": 1}
    ids = [item["log_id"] for item in result["entries"] if item["sender"] == "me"]
    assert ids == ["R-004"]


def test_year_rolls_back_when_the_calendar_date_is_after_the_reference():
    rolled = build_timeline(2030, [entry(timestamp_raw="Dec 30, 9:00 PM", reference_date="2027-01-03")])
    item = rolled["entries"][0]
    assert item["timestamp_iso"] == "2026-12-30T21:00"
    assert item["year_assumed"] is False
    assert item["timestamp_inferred"] is False
    assert item["needs_review"] is False

    kept = build_timeline(2020, [entry(timestamp_raw="Jan 2, 9:00 PM", reference_date="2027-01-03")])
    assert kept["entries"][0]["timestamp_iso"] == "2027-01-02T21:00"
    assert kept["entries"][0]["year_assumed"] is False

    same_day = build_timeline(2020, [entry(timestamp_raw="Jan 3, 11:00 PM", reference_date="2027-01-03")])
    assert same_day["entries"][0]["timestamp_iso"] == "2027-01-03T23:00"
    assert same_day["entries"][0]["year_assumed"] is False

    explicit = build_timeline(
        2030,
        [entry(timestamp_raw="Dec 30, 2025, 9:00 PM", reference_date="2027-01-03")],
    )
    assert explicit["entries"][0]["timestamp_iso"] == "2025-12-30T21:00"
    assert explicit["entries"][0]["year_assumed"] is False

    bare = build_timeline(2030, [entry(timestamp_raw="Dec 30, 9:00 PM")])
    assert bare["entries"][0]["timestamp_iso"] == "2030-12-30T21:00"
    assert bare["entries"][0]["year_assumed"] is True

    korean = build_timeline(2030, [entry(timestamp_raw="12월 30일 오후 9:00", reference_date="2027-01-03")])
    assert korean["entries"][0]["timestamp_iso"] == "2026-12-30T21:00"
    assert korean["entries"][0]["year_assumed"] is False

    korean_year = build_timeline(
        2030,
        [entry(timestamp_raw="2025년 12월 30일 오후 9:00", reference_date="2027-01-03")],
    )
    assert korean_year["entries"][0]["timestamp_iso"] == "2025-12-30T21:00"
    assert korean_year["entries"][0]["year_assumed"] is False


def test_year_assumed_follows_the_date_a_row_inherits():
    result = build_timeline(
        2026,
        [
            entry(message_index=0, timestamp_raw="Dec 30, 9:00 PM", text="anchor"),
            entry(message_index=1, timestamp_raw="9:05 PM", text="later"),
            entry(message_index=2, timestamp_raw="", text="blank"),
        ],
    )
    found = by_text(result)
    assert found["anchor"]["timestamp_iso"] == "2026-12-30T21:00"
    assert found["anchor"]["year_assumed"] is True
    assert found["anchor"]["timestamp_inferred"] is False
    assert found["later"]["timestamp_iso"] == "2026-12-30T21:05"
    assert found["later"]["year_assumed"] is True
    assert found["later"]["timestamp_inferred"] is True
    assert found["blank"]["year_assumed"] is True
    assert found["blank"]["timestamp_iso"] == "2026-12-30T21:05"

    explicit = build_timeline(
        2026,
        [
            entry(message_index=0, timestamp_raw="2026-12-02 22:02", text="dated"),
            entry(message_index=1, timestamp_raw="10:15 PM", text="clock"),
        ],
    )
    found = by_text(explicit)
    assert found["dated"]["year_assumed"] is False
    assert found["dated"]["timestamp_inferred"] is False
    assert found["clock"]["timestamp_iso"] == "2026-12-02T22:15"
    assert found["clock"]["year_assumed"] is False
    assert found["clock"]["timestamp_inferred"] is True

    relative = build_timeline(2026, [entry(timestamp_raw="Yesterday 9:14 PM", reference_date="2026-12-11")])
    assert relative["entries"][0]["year_assumed"] is False
    assert relative["entries"][0]["timestamp_iso"] == "2026-12-10T21:14"

    unresolved = build_timeline(2026, [entry(timestamp_raw="Yesterday 9:14 PM")])
    assert unresolved["entries"][0]["year_assumed"] is False
    assert unresolved["entries"][0]["timestamp_iso"] is None

    forced = build_timeline(
        2026,
        [
            entry(
                timestamp_raw="Dec 30, 9:00 PM",
                timestamp_override="2026-12-03T09:14",
                reference_date="2027-01-03",
            )
        ],
    )
    assert forced["entries"][0]["timestamp_iso"] == "2026-12-03T09:14"
    assert forced["entries"][0]["year_assumed"] is False
    assert forced["entries"][0]["timestamp_inferred"] is False


def test_repeated_messages_inside_one_screenshot_are_kept():
    result = build_timeline(
        2026,
        [
            entry(image_id="a", message_index=1, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="a", message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    assert [item["log_id"] for item in result["entries"]] == ["R-001", "R-002"]
    assert [item["duplicate_of"] for item in result["entries"]] == [None, None]
    assert result["duplicates_removed"] == 0
    assert result["total"] == 2


def test_overlap_matches_occurrence_by_occurrence():
    two_then_one = build_timeline(
        2026,
        [
            entry(image_id="a", image_index=0, message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="a", image_index=0, message_index=1, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="b", image_index=1, message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    rows = two_then_one["entries"]
    assert [item["log_id"] for item in rows] == ["R-001", "R-002", None]
    assert rows[2]["duplicate_of"] == "R-001"
    assert two_then_one["total"] == 2
    assert two_then_one["duplicates_removed"] == 1

    one_then_two = build_timeline(
        2026,
        [
            entry(image_id="a", image_index=0, message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="b", image_index=1, message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="b", image_index=1, message_index=1, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    rows = one_then_two["entries"]
    assert rows[0]["log_id"] == "R-001"
    assert rows[0]["duplicate_of"] is None
    assert rows[1]["log_id"] is None
    assert rows[1]["duplicate_of"] == "R-001"
    assert rows[2]["log_id"] == "R-002"
    assert rows[2]["duplicate_of"] is None
    assert one_then_two["total"] == 2
    assert one_then_two["duplicates_removed"] == 1


def test_overlap_dedupe_ignores_sender_label():
    result = build_timeline(
        2026,
        [
            entry(
                image_id="a",
                image_index=0,
                account="xx.lucas.xx",
                sender="them",
                text="answer me",
                timestamp_raw="Dec 2, 10:02 PM",
            ),
            entry(
                image_id="b",
                image_index=1,
                account="xx.lucas.xx",
                sender="xx.lucas.xx",
                text="Answer   Me",
                timestamp_raw="Dec 2, 10:02 PM",
            ),
        ],
    )
    first, second = result["entries"]
    assert first["log_id"] == "R-001"
    assert first["sender"] == "them"
    assert first["account"] == "xx.lucas.xx"
    assert second["duplicate_of"] == "R-001"
    assert second["sender"] == "xx.lucas.xx"
    assert second["account"] == "xx.lucas.xx"
    assert result["duplicates_removed"] == 1
    assert result["accounts"][0]["count"] == 1


def test_my_messages_do_not_dedupe_against_theirs():
    result = build_timeline(
        2026,
        [
            entry(image_id="a", sender="me", text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="b", image_index=1, sender="them", text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    assert result["duplicates_removed"] == 0
    assert result["total"] == 2


def test_undated_rows_are_not_duplicates_of_each_other():
    result = build_timeline(
        2026,
        [
            entry(image_id="a", image_index=0, text="answer me", timestamp_raw="Yesterday 9:14 PM"),
            entry(image_id="b", image_index=1, text="answer me", timestamp_raw="Yesterday 9:14 PM"),
        ],
    )
    assert result["duplicates_removed"] == 0
    assert result["total"] == 2
    assert [item["duplicate_of"] for item in result["entries"]] == [None, None]
    assert [item["timestamp_iso"] for item in result["entries"]] == [None, None]


def test_manual_rows_are_not_part_of_duplicate_matching():
    after = build_timeline(
        2026,
        [
            entry(image_id="shot", image_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="manual", image_index=1, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    assert [item["duplicate_of"] for item in after["entries"]] == [None, None]
    assert after["total"] == 2

    before = build_timeline(
        2026,
        [
            entry(image_id="manual", image_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="shot", image_index=1, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    assert [item["duplicate_of"] for item in before["entries"]] == [None, None]
    assert before["total"] == 2

    between = build_timeline(
        2026,
        [
            entry(image_id="a", image_index=0, message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="manual", image_index=1, message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="b", image_index=2, message_index=0, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
            entry(image_id="b", image_index=2, message_index=1, text="answer me", timestamp_raw="Dec 2, 10:02 PM"),
        ],
    )
    rows = between["entries"]
    assert rows[0]["log_id"] == "R-001"
    assert rows[1]["image_id"] == "manual"
    assert rows[1]["duplicate_of"] is None
    assert rows[2]["duplicate_of"] == "R-001"
    assert rows[3]["duplicate_of"] is None
    assert rows[3]["log_id"] is not None
    assert between["duplicates_removed"] == 1


def test_linked_to_does_not_rewrite_account_or_merge_rows():
    result = build_timeline(
        2026,
        [
            entry(
                image_id="a",
                image_index=0,
                account="mike.r",
                sender="them",
                text="answer me",
                timestamp_raw="Dec 2, 10:02 PM",
                linked_to="",
            ),
            entry(
                image_id="b",
                image_index=1,
                account="xx.lucas.xx",
                sender="xx.lucas.xx",
                text="answer me",
                timestamp_raw="Dec 2, 10:02 PM",
                linked_to="mike.r",
            ),
        ],
    )
    assert result["duplicates_removed"] == 0
    assert result["total"] == 2
    mike, lucas = result["entries"]
    assert mike["account"] == "mike.r"
    assert mike["linked_to"] == ""
    assert lucas["account"] == "xx.lucas.xx"
    assert lucas["linked_to"] == "mike.r"
    links = {item["account"]: item["linked_to"] for item in result["accounts"]}
    assert links == {"mike.r": "", "xx.lucas.xx": "mike.r"}


def test_account_linked_to_is_the_first_non_empty():
    result = build_timeline(
        2026,
        [
            entry(message_index=0, text="one", timestamp_raw="Dec 2, 10:02 PM", linked_to="  "),
            entry(message_index=1, text="two", timestamp_raw="Dec 2, 10:09 PM", linked_to=" zoe "),
            entry(message_index=2, text="three", timestamp_raw="Dec 2, 10:15 PM", linked_to="other"),
        ],
    )
    assert [item["linked_to"] for item in result["entries"]] == ["", "zoe", "other"]
    assert result["accounts"][0]["linked_to"] == "zoe"
    missing = build_timeline(2026, [entry(timestamp_raw="Dec 2, 10:02 PM")])
    assert missing["entries"][0]["linked_to"] == ""
    assert missing["accounts"][0]["linked_to"] == ""


def test_date_without_a_time_needs_review():
    for raw in ("Dec 2", "2026-12-02", "12월 2일"):
        item = build_timeline(2026, [entry(timestamp_raw=raw)])["entries"][0]
        assert item["timestamp_iso"] is None
        assert item["needs_review"] is True
