import html
import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "screenshots"
DEVON = "devon.demo"
FOX = "quietfox.demo"
PRIYA = "priya.demo"

UNWANTED = ["unwanted_contact"]
ANY = ["unwanted_contact", "insult", "threat", "stalking"]
NONE = ["none"]
SOFT = ["none", "unwanted_contact"]
WATCHED = ["stalking", "threat"]

LIGHT = {"bg": "#f7f7f5", "bar": "#ffffff", "them": "#e6e6e1", "me": "#cfe3dc", "fg": "#1d1d1b", "soft": "#6a6a64"}
DARK = {"bg": "#1c1d20", "bar": "#26272b", "them": "#34363b", "me": "#2f5d56", "fg": "#f1f1ee", "soft": "#a5a7ad"}

OVERLAP = [
    ("Dec 2, 8:31 PM", "2026-12-02T20:31", [
        ("them", "you're pathetic and everyone knows it", ["insult"]),
        ("them", "answer me", UNWANTED),
        ("them", "i know which bus you take home", WATCHED),
    ]),
]

SHOTS = [
    {"file": "01_first_contact.png", "account": DEVON, "groups": [
        ("Nov 28, 6:12 PM", "2026-11-28T18:12", [
            ("them", "hey, saw you at the library today", SOFT),
            ("me", "Hi, do I know you?", NONE),
            ("them", "not yet. you should give me a chance", SOFT),
            ("me", "I'm not interested, but thanks.", NONE),
        ]),
    ]},
    {"file": "02_repeated_messages.png", "account": DEVON, "groups": [
        ("Nov 30, 9:05 PM", "2026-11-30T21:05", [
            ("them", "hey", SOFT),
            ("them", "hello?", SOFT),
            ("them", "hello?", SOFT),
        ]),
        ("Nov 30, 11:48 PM", "2026-11-30T23:48", [
            ("them", "i can see you're online", ["unwanted_contact", "stalking"]),
            ("them", "answer me", UNWANTED),
        ]),
    ]},
    {"file": "03_escalation.png", "account": DEVON, "groups": [
        ("Dec 2, 8:15 PM", "2026-12-02T20:15", [
            ("them", "you think you're too good for me", ["unwanted_contact", "insult"]),
            ("me", "Please stop messaging me.", NONE),
        ]),
        *OVERLAP,
    ]},
    {"file": "04_escalation_overlap.png", "account": DEVON, "groups": [
        *OVERLAP,
        ("Dec 2, 10:47 PM", "2026-12-02T22:47", [
            ("them", "nice blue coat today btw", ["stalking", "unwanted_contact"]),
            ("me", "This is scaring me. Stop.", NONE),
            ("them", "good", ANY),
        ]),
    ]},
    {"file": "05_photo_threat.png", "account": DEVON, "groups": [
        ("Dec 4, 7:02 AM", "2026-12-04T07:02", [
            ("them", "you blocked my calls. big mistake", ["threat", "unwanted_contact"]),
            ("them", "i'll post those photos if you don't reply by tonight", ["threat"]),
        ]),
        ("Dec 4, 9:40 PM", "2026-12-04T21:40", [
            ("them", "time's up", ["threat", "unwanted_contact"]),
            ("them", "you're going to regret this", ["threat"]),
        ]),
    ]},
    {"file": "07_second_account.png", "account": FOX, "taken_on": "2026-12-07", "groups": [
        ("Yesterday 9:14 PM", "2026-12-06T21:14", [
            ("them", "blocking me won't work", ["unwanted_contact", "stalking", "threat"]),
            ("them", "made a new account just for you", ["unwanted_contact", "stalking"]),
        ]),
        ("Today 7:55 AM", "2026-12-07T07:55", [
            ("them", "still taking the 8:10 bus?", WATCHED),
            ("me", "Who is this?", NONE),
        ]),
    ]},
    {"file": "08_second_account_threat.png", "account": FOX, "groups": [
        ("Dec 9, 10:22 PM", "2026-12-09T22:22", [
            ("them", "you'll find out soon", ["threat", "unwanted_contact"]),
            ("them", "i'll be outside your class on friday", WATCHED),
            ("me", "I am reporting this.", NONE),
        ]),
    ]},
    {"file": "09_cropped_no_name.png", "account": DEVON, "header": False, "dark": True, "groups": [
        ("Dec 10, 6:30 PM", "2026-12-10T18:30", [
            ("them", "tell your friends to stop messaging me", SOFT),
            ("them", "last chance before i send them to your whole school", ["threat"]),
        ]),
    ]},
    {"file": "10_ordinary_chat.png", "account": PRIYA, "groups": [
        ("Dec 5, 4:10 PM", "2026-12-05T16:10", [
            ("them", "did you finish the chem lab?", NONE),
            ("me", "almost, my graph looks like a dying worm lol", NONE),
            ("them", "i'm going to kill you if you don't share it 😂", NONE),
            ("me", "haha ok sending now", NONE),
        ]),
    ]},
]
COPY = {"file": "06_photo_threat_copy.png", "copy_of": "05_photo_threat.png"}


def page_html(shot):
    theme = DARK if shot.get("dark") else LIGHT
    parts = [
        "<html><body style=\"margin:0;width:420px;font:16px/1.4 'DejaVu Sans','Noto Color Emoji',sans-serif;",
        f"background:{theme['bg']};color:{theme['fg']}\">",
    ]
    if shot.get("header", True):
        parts.append(
            f"<div style=\"padding:14px 16px;background:{theme['bar']};font-weight:bold;"
            f"border-bottom:1px solid {theme['them']}\">{html.escape(shot['account'])}</div>"
        )
    parts.append("<div style='padding:12px 14px 18px'>")
    for label, _, messages in shot["groups"]:
        parts.append(f"<div style='text-align:center;font-size:13px;color:{theme['soft']};margin:12px 0'>{label}</div>")
        for who, text, _ in messages:
            side = "flex-end" if who == "me" else "flex-start"
            parts.append(
                f"<div style='display:flex;justify-content:{side};margin:6px 0'><div style='max-width:285px;"
                f"padding:9px 12px;border-radius:6px;background:{theme[who]}'>{html.escape(text)}</div></div>"
            )
    parts.append("</div></body></html>")
    return "".join(parts)


def truth():
    seen = {}
    shots = []
    for shot in SHOTS:
        counts = {}
        rows = []
        for label, iso, messages in shot["groups"]:
            for who, text, categories in messages:
                key = (shot["account"], who, text, iso)
                counts[key] = counts.get(key, 0) + 1
                duplicate = counts[key] <= seen.get(key, 0)
                rows.append({"sender": who, "text": text, "timestamp_raw": label, "timestamp_iso": iso,
                             "accepted_categories": categories, "duplicate": duplicate})
        for key, count in counts.items():
            seen[key] = max(seen.get(key, 0), count)
        shots.append({"file": shot["file"], "account": shot["account"], "name_visible": shot.get("header", True),
                      "taken_on": shot.get("taken_on"), "messages": rows})
    return {"note": "Synthetic conversations. All names and accounts are invented.", "exact_copies": [COPY], "screenshots": shots}


def main():
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 420, "height": 100}, device_scale_factor=2)
        for shot in SHOTS:
            page.set_content(page_html(shot))
            page.screenshot(path=str(OUT / shot["file"]), full_page=True)
        browser.close()
    shutil.copyfile(OUT / COPY["copy_of"], OUT / COPY["file"])
    (ROOT / "truth.json").write_text(json.dumps(truth(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
