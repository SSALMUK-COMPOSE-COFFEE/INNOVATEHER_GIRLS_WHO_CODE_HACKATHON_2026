import json
import sys
from pathlib import Path

from app.config import MAX_IMAGE_BYTES
from app.extract import extract_image
from app.main import detect_image_mime


def main() -> None:
    if len(sys.argv) != 2:
        sys.stderr.write("usage: smoke_extract.py IMAGE\n")
        raise SystemExit(2)
    data = Path(sys.argv[1]).read_bytes()
    if len(data) > MAX_IMAGE_BYTES:
        sys.stderr.write("file too large\n")
        raise SystemExit(1)
    mime = detect_image_mime(data)
    if mime is None:
        sys.stderr.write("unsupported image type\n")
        raise SystemExit(1)
    json.dump(extract_image(data, mime), sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
