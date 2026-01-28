from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from story5_0_request_queue.request_queue.io import JobQueuePaths, read_json
from story5_0_request_queue.request_queue.state_machine import QUEUE_JSON, RESULT_JSON


def find_job(paths: JobQueuePaths, job_id: str) -> Optional[Path]:
    for base in (paths.pending, paths.running, paths.done, paths.failed):
        p = base / job_id
        if p.exists():
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["query", "retrieval"], required=True)
    ap.add_argument("--out_root", default="outputs/request_queue")
    ap.add_argument("--job_id", required=True)
    args = ap.parse_args()

    root = Path(args.out_root) / args.kind
    paths = JobQueuePaths(root)
    paths.ensure()

    job_dir = find_job(paths, args.job_id)
    if job_dir is None:
        raise SystemExit(f"job not found: {args.job_id} under {root}")

    q = read_json(job_dir / QUEUE_JSON)
    print("job_dir:", job_dir)
    print("status:", q.get("status"))
    print("attempts:", q.get("attempts"))
    print("last_error_type:", q.get("last_error_type"))
    print("last_error_message:", q.get("last_error_message"))

    rpath = job_dir / RESULT_JSON
    if rpath.exists():
        r = read_json(rpath)
        print("result keys:", list(r.keys()))
    else:
        print("result: (none)")

if __name__ == "__main__":
    main()
