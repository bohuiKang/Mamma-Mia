from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, Optional

from story5_0_request_queue.request_queue.io import (
    JobQueuePaths,
    move_dir_atomic_overwrite,
    read_json,
    write_json_atomic,
    now_ts,
    remove_dir_tree,
)
from story5_0_request_queue.request_queue.state_machine import (
    QUEUE_JSON,
    REQUEST_JSON,
    RESULT_JSON,
    enqueue_job,
)

MAX_ATTEMPTS_DEFAULT = 3


def pick_one_dir(root: Path) -> Optional[Path]:
    if not root.exists():
        return None
    for p in sorted(root.iterdir()):
        if p.is_dir():
            return p
    return None


def mark(job_dir: Path, *, status: str, attempts: int, error_type: Optional[str], error_message: Optional[str]) -> None:
    qpath = job_dir / QUEUE_JSON
    rec = read_json(qpath)
    rec["status"] = status
    rec["attempts"] = attempts
    rec["last_attempt_at"] = now_ts()
    rec["last_error_type"] = error_type
    rec["last_error_message"] = error_message
    rec["updated_at"] = now_ts()
    write_json_atomic(qpath, rec)


def process_query_stub(job_dir: Path, request: Dict[str, Any]) -> Dict[str, Any]:
    """
    MVP stub:
    - pretend Qwen parse + CLIP text embedding prep
    """
    raw_text = request.get("raw_text", "")
    return {
        "ok": True,
        "dsl_stub": {
            "raw_text": raw_text,
            "target": "person",
            "clauses": [],
        },
        "notes": "stub: replace with qwen_parser + dsl_to_clip later",
    }


def process_retrieval_stub(job_dir: Path, request: Dict[str, Any]) -> Dict[str, Any]:
    """
    MVP stub:
    - scan outputs/queue/done for existing events
    - return top_k newest by folder name sort (placeholder)
    """
    done_root = Path(request.get("done_root", "outputs/queue/done"))
    top_k = int(request.get("top_k", 5))

    events = []
    if done_root.exists():
        for p in sorted([x for x in done_root.iterdir() if x.is_dir()])[:top_k]:
            events.append({
                "event_id": p.name,
                "has_clip": (p / "clip.mp4").exists(),
                "has_meta": (p / "meta.json").exists(),
                "has_thumb": (p / "thumb.jpg").exists(),
                "path": str(p),
            })

    return {
        "ok": True,
        "results": events,
        "notes": "stub: replace with CLIP re-score + ranking later",
    }


def run_once(queue_root: Path, kind: str, max_attempts: int, force_fail: Optional[str]) -> int:
    paths = JobQueuePaths(queue_root)
    paths.ensure()

    job = pick_one_dir(paths.pending)
    if job is None:
        return 0

    job_id = job.name
    running_dir = paths.running / job_id
    move_dir_atomic_overwrite(job, running_dir)

    q = read_json(running_dir / QUEUE_JSON)
    attempts = int(q.get("attempts", 0))
    req = read_json(running_dir / REQUEST_JSON)

    # optional failure injection for smoke
    if force_fail in ("retryable", "nonretry"):
        attempts += 1
        err_type = "transient" if force_fail == "retryable" else "bad_request"
        err_msg = "simulated transient failure" if force_fail == "retryable" else "simulated non-retry failure"
        retryable = (force_fail == "retryable") and (attempts < max_attempts)
        if retryable:
            mark(running_dir, status="pending", attempts=attempts, error_type=err_type, error_message=err_msg)
            move_dir_atomic_overwrite(running_dir, paths.pending / job_id)
            return 1
        else:
            mark(running_dir, status="failed", attempts=attempts, error_type=err_type, error_message=err_msg)
            move_dir_atomic_overwrite(running_dir, paths.failed / job_id)
            return 1

    # success path
    if kind == "query":
        result = process_query_stub(running_dir, req)
    elif kind == "retrieval":
        result = process_retrieval_stub(running_dir, req)
    else:
        attempts += 1
        mark(running_dir, status="failed", attempts=attempts, error_type="bad_request", error_message=f"unknown kind: {kind}")
        move_dir_atomic_overwrite(running_dir, paths.failed / job_id)
        return 1

    write_json_atomic(running_dir / RESULT_JSON, result)

    # idempotent: if done exists already, just cleanup running dir
    done_dst = paths.done / job_id
    if done_dst.exists():
        remove_dir_tree(running_dir)
        return 1

    mark(running_dir, status="done", attempts=attempts, error_type=None, error_message=None)
    move_dir_atomic_overwrite(running_dir, done_dst)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["query", "retrieval"], required=True)
    ap.add_argument("--out_root", type=str, default="outputs/request_queue")
    ap.add_argument("--max_attempts", type=int, default=MAX_ATTEMPTS_DEFAULT)

    # enqueue
    ap.add_argument("--enqueue", action="store_true")
    ap.add_argument("--job_id", type=str, default=None)
    ap.add_argument("--raw_text", type=str, default=None)
    ap.add_argument("--top_k", type=int, default=5)
    ap.add_argument("--done_root", type=str, default="outputs/queue/done")

    # smoke failure injection
    ap.add_argument("--force_fail", choices=[None, "retryable", "nonretry"], default=None)

    args = ap.parse_args()

    queue_root = Path(args.out_root) / args.kind

    if args.enqueue:
        if not args.job_id:
            raise SystemExit("--job_id is required with --enqueue")
        if args.kind == "query":
            req = {"raw_text": args.raw_text or "", "schema_version": "v1"}
        else:
            req = {"done_root": args.done_root, "top_k": args.top_k}
        dst = enqueue_job(root_dir=queue_root, job_id=args.job_id, kind=args.kind, request=req)
        print(f"[enqueue] {args.kind}:{args.job_id} -> {dst}")

    did = run_once(queue_root=queue_root, kind=args.kind, max_attempts=args.max_attempts, force_fail=args.force_fail)
    if did == 0:
        print("[run_once] no pending job")
    else:
        print("[run_once] processed 1 job")


if __name__ == "__main__":
    main()
