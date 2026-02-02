from __future__ import annotations

import argparse

from story5_1_clip.src.app.offline_meta_only import (
    OfflineMetaOnlyConfig,
    run_offline_meta_only_from_jsonl,
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", required=True)
    ap.add_argument("--dets_jsonl", required=True, help="realtime results jsonl (YOLO output per frame)")
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--out_dir", default="outputs/events")
    ap.add_argument("--camera_id", default="cam-sample")
    ap.add_argument("--search_id", default="search-sample")
    ap.add_argument("--priority", type=int, default=1, help="1=realtime, 2=history")
    ap.add_argument("--pre_ms", type=int, default=5000)
    ap.add_argument("--post_ms", type=int, default=5000)
    ap.add_argument("--min_hits", type=int, default=5)
    ap.add_argument("--max_gap_ms", type=int, default=1200)

    args = ap.parse_args()

    cfg = OfflineMetaOnlyConfig(
        seconds=float(args.seconds),
        fps=float(args.fps),
        out_dir=str(args.out_dir),
        camera_id=str(args.camera_id),
        search_id=str(args.search_id),
        priority=int(args.priority),
        pre_ms=int(args.pre_ms),
        post_ms=int(args.post_ms),
        min_hits=int(args.min_hits),
        max_gap_ms=int(args.max_gap_ms),
    )

    res = run_offline_meta_only_from_jsonl(
        uri=str(args.uri),
        dets_jsonl=str(args.dets_jsonl),
        cfg=cfg,
    )
    print("DONE", res)


if __name__ == "__main__":
    main()
