from __future__ import annotations

import argparse
import json
from pathlib import Path

from story4_1_worker.src.worker.enqueue import enqueue_event_package
from story4_1_worker.src.worker.queue_paths import default_queue_paths
from story4_1_worker.src.worker.worker import run_once


def _print_state(event_id: str) -> None:
    q = default_queue_paths()
    for bucket in ["pending", "processing", "done", "failed"]:
        p = q.root / bucket / event_id / "queue.json"
        if p.exists():
            obj = json.loads(p.read_text(encoding="utf-8"))
            print(f"[state:{bucket}] {obj}")

            # story4-3: thumb check (non-fatal)
            if bucket == "done":
                thumb = q.root / "done" / event_id / "thumb.jpg"
                if thumb.exists():
                    print(f"[thumb] OK: {thumb}")
                else:
                    print("[thumb] MISSING (non-fatal)")

            return
    print("[state] queue.json not found in any bucket")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--event_dir", type=str, default="")
    ap.add_argument("--mode", type=str, default="copy", choices=["copy", "move"])
    ap.add_argument("--enqueue_only", action="store_true")
    ap.add_argument("--run_once", action="store_true")
    args = ap.parse_args()

    if args.event_dir:
        dst = enqueue_event_package(Path(args.event_dir), mode=args.mode)
        print(f"[enqueue] {dst}")

    if args.enqueue_only:
        return

    if args.run_once or not args.event_dir:
        processed, event_id = run_once()
        print(f"[worker] processed={processed}, event_id={event_id}")
        if event_id:
            _print_state(event_id)


if __name__ == "__main__":
    main()