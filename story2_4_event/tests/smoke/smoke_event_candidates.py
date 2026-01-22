from __future__ import annotations

import argparse
import time

from story2_1_io.src.io.frame_source import FrameSource, SourceConfig
from story2_1_io.src.io.scheduler import ScheduleConfig

from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig
from story2_3_track.src.track.bytetrack_sv import ByteTrackSV, ByteTrackConfig

from story2_4_event.src.event.event_selector import EventSelector, EventConfig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", required=True)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=float, default=10.0)

    # YOLO
    ap.add_argument("--yolo_conf", type=float, default=0.25)
    ap.add_argument("--yolo_imgsz", type=int, default=640)
    ap.add_argument("--yolo_device", default=None)

    # ByteTrack (supervision 0.27.0)
    ap.add_argument("--track_activation_threshold", type=float, default=0.25)
    ap.add_argument("--lost_track_buffer", type=int, default=30)
    ap.add_argument("--minimum_matching_threshold", type=float, default=0.8)
    ap.add_argument("--minimum_consecutive_frames", type=int, default=1)

    # Event selector
    ap.add_argument("--min_hits", type=int, default=5)
    ap.add_argument("--max_gap_ms", type=int, default=1200)
    ap.add_argument("--min_duration_ms", type=int, default=0)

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

    sel = EventSelector(EventConfig(
        min_hits=args.min_hits,
        max_gap_ms=args.max_gap_ms,
        min_duration_ms=args.min_duration_ms,
    ))

    t0 = time.time()
    frames = 0

    for pkt in src.packets():
        frames += 1
        dets = yolo.detect_person(pkt.frame_bgr)
        tracks = bt.update(dets)
        events = sel.update(pkt.ts_ms, tracks)

        if frames <= 5 or frames % 10 == 0:
            uniq = sorted({t.track_id for t in tracks if t.track_id >= 0})
            print(f"[{frames:04d}] ts={pkt.ts_ms} dets={len(dets)} tracks={len(tracks)} uniq_ids={uniq[:10]} events={len(events)}")

        for e in events:
            if e.status == "START":
                print(f"EVENT_START id={e.event_id} track={e.track_id} ts={e.start_ts_ms} reason={e.reason} frames_seen={e.frames_seen}")
            else:
                print(f"EVENT_END   id={e.event_id} track={e.track_id} ts={e.end_ts_ms} reason={e.reason} dur_ms={e.duration_ms} frames_seen={e.frames_seen}")

        if (time.time() - t0) >= args.seconds:
            break

    # flush pending tracks (optional)
    for e in sel.flush(int(time.time() * 1000)):
        print(f"EVENT_END   id={e.event_id} track={e.track_id} ts={e.end_ts_ms} reason={e.reason} dur_ms={e.duration_ms} frames_seen={e.frames_seen}")

    dt = time.time() - t0
    print(f"\nDONE frames={frames} sec={dt:.2f} emit_rate={frames/dt:.2f} fps")


if __name__ == "__main__":
    main()
