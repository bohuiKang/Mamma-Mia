from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from hw_ai.upload.queue.io import write_json_atomic, now_ts
from hw_ai.upload.queue.state_machine import UPLOAD_QUEUE_JSON


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--event_id", required=True, help="event dir name under event_root (e.g. trk12-e3)")
    ap.add_argument("--event_root", default="outputs/events", help="root that contains event dirs")
    ap.add_argument("--upload_root", default="outputs/upload_queue", help="upload queue root")
    args = ap.parse_args()

    event_root = Path(args.event_root)
    src_event_dir = event_root / args.event_id
    if not src_event_dir.exists() or not src_event_dir.is_dir():
        raise SystemExit(f"missing src_event_dir: {src_event_dir}")

    upload_root = Path(args.upload_root)
    pending_dir = upload_root / "pending"
    job_dir = pending_dir / args.event_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # expected files
    need = ["clip.mp4", "meta.json", "thumb.jpg"]
    copied = []
    for name in need:
        src = src_event_dir / name
        if not src.exists():
            raise SystemExit(f"missing required file: {src}")
        dst = job_dir / name
        copy_file(src, dst)
        copied.append(name)

    # queue.json (state)
    rec = {
        "job_id": args.event_id,
        "status": "pending",
        "attempts": 0,
        "created_at": now_ts(),
        "updated_at": now_ts(),
        "next_attempt_at": None,
        "last_error_type": None,
        "last_error_message": None,
        "http_status": None,
    }
    write_json_atomic(job_dir / UPLOAD_QUEUE_JSON, rec)

    print("[enqueue_v2] upload_root:", upload_root)
    print("[enqueue_v2] pending_dir:", pending_dir)
    print("[enqueue_v2] job_dir    :", job_dir)
    print("[enqueue_v2] state_file :", job_dir / UPLOAD_QUEUE_JSON)
    print("[enqueue_v2] files      :", copied + [UPLOAD_QUEUE_JSON])


if __name__ == "__main__":
    main()
