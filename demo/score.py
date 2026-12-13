import json
import sys
import unicodedata
from pathlib import Path

TRUTH = json.loads((Path(__file__).resolve().parent / "truth.json").read_text(encoding="utf-8"))


def norm(text):
    return " ".join(unicodedata.normalize("NFC", text).replace("’", "'").split())


def main():
    run = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    totals = dict(expected=0, returned=0, text=0, sender=0, account=0, date=0, category=0, duplicate=0)
    errors = []
    by_image = {}
    for entry in run["timeline"]["entries"]:
        by_image.setdefault(entry["image_id"], []).append(entry)
    for shot in TRUTH["screenshots"]:
        got = sorted(by_image.get(run["files"][shot["file"]], []), key=lambda e: e["message_index"])
        want = shot["messages"]
        totals["expected"] += len(want)
        totals["returned"] += len(got)
        if len(got) != len(want):
            errors.append(f"{shot['file']}: expected {len(want)} lines, got {len(got)}")
        for index, (w, g) in enumerate(zip(want, got), 1):
            checks = {
                "text": (norm(w["text"]), norm(g["text"])),
                "sender": (w["sender"], "me" if g["sender"] == "me" else "them"),
                "account": (shot["account"], g["account"]),
                "date": (w["timestamp_iso"], g["timestamp_iso"]),
                "duplicate": (w["duplicate"], bool(g["duplicate_of"])),
            }
            for name, (expected, actual) in checks.items():
                if expected == actual:
                    totals[name] += 1
                else:
                    errors.append(f"{shot['file']} line {index} {name}: expected {expected!r}, got {actual!r}")
            if g["category"] in w["accepted_categories"]:
                totals["category"] += 1
            else:
                errors.append(f"{shot['file']} line {index} category: {w['text']!r} accepted {w['accepted_categories']}, got {g['category']}")
    print(json.dumps(totals))
    print("\n".join(errors) or "no errors")


if __name__ == "__main__":
    main()
