from __future__ import annotations

import argparse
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


def pick_one_dir(root: Path) -> Optional[Path]:
    if not root.exists():
        return None
    for p in sorted(root.iterdir()):
        if p.is_dir():
            return p
    return None


def mark_attempt(
    job_dir: Path,
    *,
    status: str,
    attempts: int,
    error_type: Optional[str],
    error_message: Optional[str],
    http_status: Optional[int],
) -> None:
    qpath = job_dir / UPLOAD_QUEUE_JSON
    rec = read_json(qpath)
    rec["status"] = status
    rec["attempts"] = attempts
    rec["last_attempt_at"] = now_ts()
    rec["last_error_type"] = error_type
    rec["last_error_message"] = error_message
    rec["http_status"] = http_status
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
        return 0  # nothing to do

    job_id = job.name
    uploading_dir = paths.uploading / job_id
    move_dir_atomic_overwrite(job, uploading_dir)

    qpath = uploading_dir / UPLOAD_QUEUE_JSON
    rec = read_json(qpath)
    attempts = int(rec.get("attempts", 0))

    # uploader 선택: mock(기본) / http
    if mode == "http":
        if not endpoint:
            raise ValueError("--endpoint is required when --mode=http")
        uploader = HttpUploader(HttpUploaderConfig(endpoint=endpoint, token=token))
        result = uploader.upload_event_dir(uploading_dir, attempts_so_far=attempts)
    else:
        uploader = MockUploader(mode=mode, fail_times=fail_times)
        result = uploader.upload_event_dir(uploading_dir, attempts_so_far=attempts)

    # success
    if result.ok:
        done_dst = paths.done / job_id
        if done_dst.exists():
            # already completed earlier; keep existing done, just cleanup current uploading dir
            remove_dir_tree(uploading_dir)
            return 1

        mark_attempt(
            uploading_dir,
            status="done",
            attempts=attempts,
            error_type=None,
            error_message=None,
            http_status=result.http_status,
        )
        move_dir_atomic_overwrite(uploading_dir, done_dst)
        return 1

    # failure
    attempts += 1
    error_type = result.error_type
    http_status = result.http_status
    error_message = result.error_message

    retryable = (error_type in ("network", "http_5xx")) and (attempts < max_attempts)
    non_retry = (error_type == "http_4xx")

    if non_retry or not retryable:
        mark_attempt(
            uploading_dir,
            status="failed",
            attempts=attempts,
            error_type=error_type,
            error_message=error_message,
            http_status=http_status,
        )
        move_dir_atomic_overwrite(uploading_dir, paths.failed / job_id)
        return 1

    # retry later: back to pending
    mark_attempt(
        uploading_dir,
        status="pending",
        attempts=attempts,
        error_type=error_type,
        error_message=error_message,
        http_status=http_status,
    )
    move_dir_atomic_overwrite(uploading_dir, paths.pending / job_id)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out_root", type=str, default="outputs/upload_queue")
    ap.add_argument("--mode", type=str, default="success", choices=["success", "flaky", "http4xx", "http5xx", "http"])
    ap.add_argument("--fail_times", type=int, default=0)
    ap.add_argument("--max_attempts", type=int, default=MAX_ATTEMPTS_DEFAULT)
    ap.add_argument("--endpoint", type=str, default="", help="Central upload endpoint (mode=http)")
    ap.add_argument("--token", type=str, default="", help="Bearer token (mode=http)")

    ap.add_argument("--enqueue_from_done", type=str, default=None, help="outputs/queue/done")
    ap.add_argument("--event_id", type=str, default=None, help="event id folder name under done/")

    args = ap.parse_args()

    upload_root = Path(args.out_root)

    if args.enqueue_from_done and args.event_id:
        done_root = Path(args.enqueue_from_done)
        done_event_dir = done_root / args.event_id
        dst = enqueue_from_done_event(event_id=args.event_id, done_event_dir=done_event_dir, upload_root=upload_root)
        print(f"[enqueue] {args.event_id} -> {dst}")

    did = run_once(
        upload_root=upload_root,
        mode=args.mode,
        fail_times=args.fail_times,
        max_attempts=args.max_attempts,
        endpoint=args.endpoint,
        token=args.token,
    )
    if did == 0:
        print("[run_once] no pending job")
    else:
        print("[run_once] processed 1 job")


if __name__ == "__main__":
    main()
