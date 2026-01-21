from __future__ import annotations

import argparse
import time

from story2_1_io.src.io.frame_source import FrameSource, SourceConfig
from story2_1_io.src.io.scheduler import ScheduleConfig
from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", required=True)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=float, default=2.0)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--device", default=None, help='e.g. "cpu", "cuda:0" (optional)')
    args = ap.parse_args()

    src = FrameSource(SourceConfig(uri=args.uri), ScheduleConfig(target_fps=args.fps))
    yolo = YoloRunner(YoloConfig(conf=args.conf, imgsz=args.imgsz, device=args.device))

    t0 = time.time()
    frames = 0
    total_det = 0

    for pkt in src.packets():
        frames += 1
        dets = yolo.detect_person(pkt.frame_bgr)
        total_det += len(dets)

        if frames <= 5 or frames % 10 == 0:
            head = dets[:3]
            print(f"[{frames:04d}] ts={pkt.ts_ms} id={pkt.frame_id} dets={len(dets)} head={head}")

        if (time.time() - t0) >= args.seconds:
            break

    dt = time.time() - t0
    print(f"\nDONE frames={frames} sec={dt:.2f} emit_rate={frames/dt:.2f} fps total_det={total_det}")

if __name__ == "__main__":
    main()
