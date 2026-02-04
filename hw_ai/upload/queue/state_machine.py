from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .io import (
    UploadQueuePaths,
    now_ts,
    write_json_atomic,
    safe_mkdir_empty,
    copy_file_if_exists,
)

UPLOAD_QUEUE_JSON = "queue.json"


def make_upload_queue_record(
    *,
    status: str,
    attempts: int,
    src_event_dir: str,
    last_error_type: Optional[str] = None,
    last_error_message: Optional[str] = None,
    http_status: Optional[int] = None,
    next_attempt_at: Optional[int] = None,
) -> Dict[str, Any]:
    ts = now_ts()
    return {
        "status": status,
        "attempts": attempts,
        "created_at": ts,
        "updated_at": ts,
        "last_attempt_at": None,
        "next_attempt_at": next_attempt_at,
        "last_error_type": last_error_type,
        "last_error_message": last_error_message,
        "http_status": http_status,
        "src_event_dir": src_event_dir,
    }


def enqueue_from_done_event(
    *,
    event_id: str,
    done_event_dir: Path,
    upload_root: Path,
) -> Path:
    paths = UploadQueuePaths(upload_root)
    paths.ensure()

    src = done_event_dir
    if not src.exists():
        raise FileNotFoundError(f"done event dir not found: {src}")

    for base in (paths.pending, paths.uploading, paths.done, paths.failed):
        if (base / event_id).exists():
            raise FileExistsError(f"upload job already exists: {base / event_id}")

    dst = paths.pending / event_id
    safe_mkdir_empty(dst)

    if not copy_file_if_exists(src / "clip.mp4", dst / "clip.mp4"):
        raise FileNotFoundError("clip.mp4 missing")
    if not copy_file_if_exists(src / "meta.json", dst / "meta.json"):
        raise FileNotFoundError("meta.json missing")
    if not copy_file_if_exists(src / "thumb.jpg", dst / "thumb.jpg"):
        raise FileNotFoundError("thumb.jpg missing")

    rec = make_upload_queue_record(
        status="pending",
        attempts=0,
        src_event_dir=str(src),
        next_attempt_at=None,
    )
    write_json_atomic(dst / UPLOAD_QUEUE_JSON, rec)
    return dst
