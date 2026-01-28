from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from .io import (
    JobQueuePaths,
    now_ts,
    write_json_atomic,
    safe_mkdir_empty,
    find_existing_job,
)

QUEUE_JSON = "queue.json"
REQUEST_JSON = "request.json"
RESULT_JSON = "result.json"


def make_record(
    *,
    status: str,
    attempts: int,
    kind: str,           # "query" | "retrieval"
    job_id: str,
    last_error_type: Optional[str] = None,
    last_error_message: Optional[str] = None,
) -> Dict[str, Any]:
    ts = now_ts()
    return {
        "kind": kind,
        "job_id": job_id,
        "status": status,
        "attempts": attempts,
        "created_at": ts,
        "updated_at": ts,
        "last_attempt_at": None,
        "last_error_type": last_error_type,
        "last_error_message": last_error_message,
    }


def update_record(rec: Dict[str, Any], **patch: Any) -> Dict[str, Any]:
    rec = dict(rec)
    rec.update(patch)
    rec["updated_at"] = now_ts()
    return rec


def enqueue_job(
    *,
    root_dir: Path,      # outputs/request_queue/query or outputs/request_queue/retrieval
    job_id: str,
    kind: str,           # "query" | "retrieval"
    request: Dict[str, Any],
) -> Path:
    paths = JobQueuePaths(root_dir)
    paths.ensure()

    existing = find_existing_job(paths, job_id)
    if existing is not None:
        raise FileExistsError(f"job already exists: {existing}")

    job_dir = paths.pending / job_id
    safe_mkdir_empty(job_dir)

    write_json_atomic(job_dir / REQUEST_JSON, request)
    rec = make_record(status="pending", attempts=0, kind=kind, job_id=job_id)
    write_json_atomic(job_dir / QUEUE_JSON, rec)

    return job_dir
