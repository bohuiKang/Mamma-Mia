from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> None:
    print(">>", " ".join(cmd))
    subprocess.check_call(cmd)


def pick_events(done_root: str) -> list[str]:
    root = Path(done_root)
    events = sorted([p.name for p in root.iterdir() if p.is_dir()])
    # filter out weird ones if needed
    return [e for e in events if e.startswith("event_")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--done_root", default="outputs/queue/done")
    ap.add_argument("--out_root", default="outputs/upload_queue")
    ap.add_argument("--success_id", default=None)
    ap.add_argument("--flaky_id", default=None)
    ap.add_argument("--http4xx_id", default=None)
    args = ap.parse_args()

    events = pick_events(args.done_root)
    if len(events) < 3 and (args.success_id is None or args.flaky_id is None or args.http4xx_id is None):
        raise SystemExit(f"Need 3 event_* folders under {args.done_root}. Found: {events}")

    success_id = args.success_id or events[0]
    flaky_id = args.flaky_id or events[1]
    http4xx_id = args.http4xx_id or events[2]

    py = [sys.executable]

    # Case 1) success
    run(py + ["-m", "story5_2_upload.worker.run_once",
              "--enqueue_from_done", args.done_root, "--event_id", success_id,
              "--out_root", args.out_root,
              "--mode", "success"])

    # Case 2) flaky: fail twice then success (enqueue first, then 3 runs)
    run(py + ["-m", "story5_2_upload.worker.run_once",
              "--enqueue_from_done", args.done_root, "--event_id", flaky_id,
              "--out_root", args.out_root,
              "--mode", "flaky", "--fail_times", "2"])
    run(py + ["-m", "story5_2_upload.worker.run_once",
              "--out_root", args.out_root,
              "--mode", "flaky", "--fail_times", "2"])
    run(py + ["-m", "story5_2_upload.worker.run_once",
              "--out_root", args.out_root,
              "--mode", "flaky", "--fail_times", "2"])

    # Case 3) http4xx -> failed
    run(py + ["-m", "story5_2_upload.worker.run_once",
              "--enqueue_from_done", args.done_root, "--event_id", http4xx_id,
              "--out_root", args.out_root,
              "--mode", "http4xx"])

    print("OK")


if __name__ == "__main__":
    main()
