from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Optional

from hw_ai.upload.queue.io import (
    UploadQueuePaths,
    move_dir_atomic_overwrite,
    now_ts,
    read_json,
    write_json_atomic,
    remove_dir_tree,
)
from hw_ai.upload.queue.state_machine import enqueue_from_done_event, UPLOAD_QUEUE_JSON
from hw_ai.upload.queue.uploader_mock import MockUploader
from hw_ai.upload.queue.uploader_http import HttpUploader, HttpUploaderConfig


MAX_ATTEMPTS_DEFAULT = 3
BACKOFF_BASE_SEC = 1.0  # ETA 계산용


def pick_one_dir(root: Path) -> Optional[Path]:
    if not root.exists():
        return None
    now = now_ts()
    for p in sorted(root.iterdir()):
        if not p.is_dir():
            continue
        rec = read_json(p / UPLOAD_QUEUE_JSON)
        eta = rec.get("next_attempt_at")
        if eta is None or eta <= now:
            return p
    return None


def mark_attempt(job_dir: Path, **patch) -> None:
    qpath = job_dir / UPLOAD_QUEUE_JSON
    rec = read_json(qpath)
    rec.update(patch)
    rec["updated_at"] = now_ts()
    write_json_atomic(qpath, rec)


def run_once(
    upload_root: Path,
    mode: str,
    fail_times: int,
    max_attempts: int,
    *,
    endpoint: str = "",
    token: str = "",
) -> int:
    paths = UploadQueuePaths(upload_root)
    paths.ensure()

    job = pick_one_dir(paths.pending)
    if job is None:
        return 0

    job_id = job.name
    uploading_dir = paths.uploading / job_id
    move_dir_atomic_overwrite(job, uploading_dir)

    rec = read_json(uploading_dir / UPLOAD_QUEUE_JSON)
    attempts = int(rec.get("attempts", 0))

    if mode == "http":
        uploader = HttpUploader(HttpUploaderConfig(endpoint=endpoint, token=token))
    else:
        uploader = MockUploader(mode=mode, fail_times=fail_times)

    result = uploader.upload_event_dir(uploading_dir, attempts_so_far=attempts)
    print(f"[upload_result] ok={result.ok} http={result.http_status} type={result.error_type} msg={result.error_message or ''}")

    if result.ok:
        mark_attempt(
            uploading_dir,
            status="done",
            attempts=attempts,
            last_error_type=None,
            last_error_message=None,
            http_status=result.http_status,
            next_attempt_at=None,
        )
        move_dir_atomic_overwrite(uploading_dir, paths.done / job_id)
        return 1

    attempts += 1
    retryable = (result.error_type in ("network", "http_5xx")) and (attempts < max_attempts)

    if not retryable:
        mark_attempt(
            uploading_dir,
            status="failed",
            attempts=attempts,
            last_error_type=result.error_type,
            last_error_message=result.error_message,
            http_status=result.http_status,
            next_attempt_at=None,
        )
        move_dir_atomic_overwrite(uploading_dir, paths.failed / job_id)
        return 1

    backoff = BACKOFF_BASE_SEC * (2 ** (attempts - 1))
    next_eta = now_ts() + int(backoff)

    mark_attempt(
        uploading_dir,
        status="pending",
        attempts=attempts,
        last_error_type=result.error_type,
        last_error_message=result.error_message,
        http_status=result.http_status,
        next_attempt_at=next_eta,
    )
    move_dir_atomic_overwrite(uploading_dir, paths.pending / job_id)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out_root", type=str, default="outputs/upload_queue")
    ap.add_argument("--mode", type=str, default="success")
    ap.add_argument("--fail_times", type=int, default=0)
    ap.add_argument("--max_attempts", type=int, default=MAX_ATTEMPTS_DEFAULT)
    ap.add_argument("--endpoint", type=str, default="")
    ap.add_argument("--token", type=str, default="")
    ap.add_argument("--enqueue_from_done", type=str, default=None)
    ap.add_argument("--event_id", type=str, default=None)

    args = ap.parse_args()
    print(f"[run_once] endpoint_arg={args.endpoint!r}")
    upload_root = Path(args.out_root)

    if args.enqueue_from_done and args.event_id:
        enqueue_from_done_event(
            event_id=args.event_id,
            done_event_dir=Path(args.enqueue_from_done) / args.event_id,
            upload_root=upload_root,
        )

    did = run_once(
        upload_root=upload_root,
        mode=args.mode,
        fail_times=args.fail_times,
        max_attempts=args.max_attempts,
        endpoint=args.endpoint,
        token=args.token,
    )
    print("[run_once]", "processed 1 job" if did else "no pending job")


if __name__ == "__main__":
    main()
