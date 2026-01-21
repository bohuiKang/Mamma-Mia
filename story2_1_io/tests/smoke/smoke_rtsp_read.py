from __future__ import annotations

import argparse
import time
from pathlib import Path

from story2_1_io.src.io.frame_source import FrameSource, SourceConfig
from story2_1_io.src.io.scheduler import ScheduleConfig

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", required=True, help='rtsp://... or video file path or "0"(webcam)')
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=float, default=5.0, help="target emit fps (ignored if --every-n is set)")
    ap.add_argument("--every-n", type=int, default=None, help="emit every N frames (overrides fps)")
    args = ap.parse_args()

    sch = ScheduleConfig(target_fps=args.fps if args.every_n is None else None, every_n_frames=args.every_n)
    src = FrameSource(SourceConfig(uri=args.uri), sch)

    t0 = time.time()
    count = 0
    for pkt in src.packets():
        count += 1
        if count <= 5 or count % 10 == 0:
            h, w = pkt.frame_bgr.shape[:2]
            print(f"[{count:04d}] ts={pkt.ts_ms} id={pkt.frame_id} shape={w}x{h}")
        if (time.time() - t0) >= args.seconds:
            break

    dt = time.time() - t0
    rate = count / dt if dt > 0 else 0.0
    print(f"\nDONE packets={count} sec={dt:.2f} emit_rate={rate:.2f} fps")

if __name__ == "__main__":
    main()
