from __future__ import annotations

import argparse
import time

from story2_1_io.src.io.frame_source import FrameSource, SourceConfig
from story2_1_io.src.io.scheduler import ScheduleConfig

from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig
from story2_3_track.src.track.bytetrack_sv import ByteTrackSV, ByteTrackConfig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", required=True)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=float, default=10.0)

    # detector
    ap.add_argument("--yolo_conf", type=float, default=0.25)
    ap.add_argument("--yolo_imgsz", type=int, default=640)
    ap.add_argument("--yolo_device", default=None)

    # tracker (supervision 0.27.0 compatible)
    ap.add_argument("--track_activation_threshold", type=float, default=0.25)
    ap.add_argument("--lost_track_buffer", type=int, default=30)
    ap.add_argument("--minimum_matching_threshold", type=float, default=0.8)
    ap.add_argument("--minimum_consecutive_frames", type=int, default=1)

    args = ap.parse_args()

    src = FrameSource(SourceConfig(uri=args.uri), ScheduleConfig(target_fps=args.fps))
    yolo = YoloRunner(YoloConfig(conf=args.yolo_conf, imgsz=args.yolo_imgsz, device=args.yolo_device))

    bt = ByteTrackSV(ByteTrackConfig(
        fps=args.fps,
        track_activation_threshold=args.track_activation_threshold,
        lost_track_buffer=args.lost_track_buffer,
        minimum_matching_threshold=args.minimum_matching_threshold,
        minimum_consecutive_frames=args.minimum_consecutive_frames,
    ))

    t0 = time.time()
    frames = 0

    for pkt in src.packets():
        frames += 1
        dets = yolo.detect_person(pkt.frame_bgr)
        tracks = bt.update(dets)

        if frames <= 5 or frames % 10 == 0:
            uniq = sorted({t.track_id for t in tracks if t.track_id >= 0})
            head = tracks[:5]
            print(f"[{frames:04d}] id={pkt.frame_id} dets={len(dets)} tracks={len(tracks)} uniq_ids={uniq[:10]} head={head}")

        if (time.time() - t0) >= args.seconds:
            break

    dt = time.time() - t0
    print(f"\nDONE frames={frames} sec={dt:.2f} emit_rate={frames/dt:.2f} fps")

if __name__ == "__main__":
    main()
