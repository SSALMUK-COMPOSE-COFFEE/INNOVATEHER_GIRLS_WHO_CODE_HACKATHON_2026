from __future__ import annotations

import os
from enum import Enum
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.formparsers import MultiPartParser

from app.config import MAX_IMAGE_BYTES, get_settings
from app.extract import extract_image
from app.limits import allow
from app.report import build_report, dates_need_confirmation
from app.timeline import build_timeline


def detect_image_mime(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class TimelineEntry(BaseModel):
    model_config = ConfigDict(extra="allow")
    key: str = ""
    image_id: str = ""
    image_index: int = 0
    message_index: int = 0
    account: str = ""
    linked_to: str = ""
    platform: str = ""
    timestamp_raw: str = ""
    timestamp_override: str | None = None
    reference_date: str | None = None
    sender: str = ""
    text: str = ""
    category: str = "none"
    severity: int = 1
    include: bool = True


class TimelineRequest(BaseModel):
    default_year: int = 2026
    entries: list[TimelineEntry] = Field(default_factory=list)


class Recipient(str, Enum):
    platform = "platform"
    school_work = "school_work"
    police = "police"


class ReportEntry(BaseModel):
    model_config = ConfigDict(extra="allow")
    log_id: str | None = None
    timestamp_iso: str | None = None
    timestamp_raw: str | None = None
    account: str = ""
    linked_to: str = ""
    sender: str = ""
    text: str = ""
    category: str = "none"
    severity: int = 1
    include: bool = True
    duplicate_of: str | None = None


class ReportRequest(BaseModel):
    recipient: Recipient
    entries: list[ReportEntry] = Field(default_factory=list)
    reporter_note: str = Field(default="", max_length=1000)
    undated_confirmed: bool = False


EXTRACT_LIMIT_MESSAGE = (
    "This demo has reached its daily limit for reading new screenshots. "
    "You can still open the sample screenshots or add messages by hand."
)

MultiPartParser.spool_max_size = MAX_IMAGE_BYTES + 1024 * 1024

app = FastAPI(title="Receipts")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm": bool(get_settings().api_key)}


@app.post("/api/extract")
async def extract(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="file too large")
    mime = detect_image_mime(data)
    if mime is None:
        raise HTTPException(status_code=415, detail="unsupported image type")
    if not allow("extract", request):
        raise HTTPException(status_code=429, detail=EXTRACT_LIMIT_MESSAGE)
    return await run_in_threadpool(extract_image, data, mime)


@app.post("/api/timeline")
def timeline(body: TimelineRequest) -> dict[str, Any]:
    payload = body.model_dump(mode="json")
    return build_timeline(payload["default_year"], payload["entries"])


@app.post("/api/report")
async def report(request: Request, body: ReportRequest) -> dict[str, Any]:
    payload = body.model_dump(mode="json")
    if not payload["undated_confirmed"] and dates_need_confirmation(payload["entries"]):
        raise HTTPException(status_code=409, detail="Some lines have no confirmed date.")
    use_model = allow("report", request)
    return await run_in_threadpool(
        build_report, payload["recipient"], payload["entries"], payload["reporter_note"], use_model
    )


_static_dir = os.environ.get("STATIC_DIR", "").strip()
if _static_dir and Path(_static_dir).is_dir():
    app.mount("/", StaticFiles(directory=_static_dir, html=True), name="site")
