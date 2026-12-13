import json
import shutil
from pathlib import Path

from app.extract import extract_image

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "demo" / "screenshots"
TARGET = ROOT / "frontend" / "public" / "samples"


def main() -> None:
    truth = json.loads((ROOT / "demo" / "truth.json").read_text(encoding="utf-8"))
    taken_on = {shot["file"]: shot["taken_on"] for shot in truth["screenshots"]}
    TARGET.mkdir(parents=True, exist_ok=True)
    results = {}
    records = []
    for path in sorted(SOURCE.glob("*.png")):
        data = path.read_bytes()
        if data not in results:
            results[data] = extract_image(data, "image/png")
        result = results[data]
        if result["status"] != "ok":
            raise SystemExit(f"{path.name}: {result['error']}")
        shutil.copyfile(path, TARGET / path.name)
        records.append({"file": path.name, "reference_date": taken_on.get(path.name), "result": result})
    (TARGET / "samples.json").write_text(json.dumps(records, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
