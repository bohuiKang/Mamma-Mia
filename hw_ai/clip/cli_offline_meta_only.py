from __future__ import annotations

import argparse
from pathlib import Path

from hw_ai.clip.offline_meta_only import (
    OfflineMetaOnlyConfig,
    run_offline_meta_only_from_jsonl,
)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run offline_meta_only from dets jsonl (no YOLO).")
    ap.add_argument("--uri", required=True, help="video uri/path (e.g. assets/sample.mp4)")
    ap.add_argument("--dets_jsonl", required=True, help="jsonl that contains dets + src_pos_frames/msec")
    ap.add_argument("--out_dir", default="outputs/events", help="output dir root")

    ap.add_argument("--cctv_id", default="cam01")
    ap.add_argument("--search_id", default="search-0")
    ap.add_argument("--priority", type=int, default=0)
    ap.add_argument("--raw_text", default="")

    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--pre_ms", type=int, default=5000)
    ap.add_argument("--post_ms", type=int, default=5000)

    ap.add_argument("--min_hits", type=int, default=3)
    ap.add_argument("--max_gap_ms", type=int, default=1500)

    args = ap.parse_args()

    cfg = OfflineMetaOnlyConfig(
        seconds=float(args.seconds),
        fps=float(args.fps),
        out_dir=str(args.out_dir),
        cctv_id=str(args.cctv_id),
        search_id=str(args.search_id),
        priority=int(args.priority),
        pre_ms=int(args.pre_ms),
        post_ms=int(args.post_ms),
        min_hits=int(args.min_hits),
        max_gap_ms=int(args.max_gap_ms),
    )

    ret = run_offline_meta_only_from_jsonl(
        uri=str(args.uri),
        dets_jsonl=str(args.dets_jsonl),
        cfg=cfg,
        raw_text=str(args.raw_text),
    )
    # 보기 쉽게 결과만 출력
    print(ret)


if __name__ == "__main__":
    main()
