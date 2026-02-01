from __future__ import annotations

import argparse
import time
import cv2

from story2_1_io.src.io.frame_source import FrameSource, SourceConfig
from story2_1_io.src.io.scheduler import ScheduleConfig
from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig
from story2_2_yolo.src.yolo.types import Det
from story2_3_track.src.track.bytetrack_sv import ByteTrackSV, ByteTrackConfig
from story2_4_event.src.event.event_selector import EventSelector, EventConfig

from story5_1_clip.src.clip.ring_buffer import RingBuffer, FrameItem
from story5_1_clip.src.clip.clip_writer import ClipConfig, ClipMeta, EventClipWriter


def _get_native_fps(uri: str) -> float:
    cap = cv2.VideoCapture(uri)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    cap.release()
    return fps if fps > 0 else 30.0


def _load_det_map_jsonl(path: str) -> dict[int, list[Det]]:
    """
    Load detection results from jsonl in a robust way.
    - Skip malformed lines
    - Skip dets without bbox fields
    """
    import json

    out: dict[int, list[Det]] = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            try:
                rec = json.loads(line)
            except Exception:
                # malformed json line -> skip
                continue

            fid = rec.get("frame_id")
            if fid is None:
                continue

            dets_in = rec.get("dets", []) or []
            dets: list[Det] = []
            for d in dets_in:
                try:
                    x1 = d.get("x1")
                    y1 = d.get("y1")
                    x2 = d.get("x2")
                    y2 = d.get("y2")
                    if x1 is None or y1 is None or x2 is None or y2 is None:
                        continue

                    score = d.get("score", d.get("conf", 0.0))
                    cls = d.get("cls", 0)

                    dets.append(
                        Det(
                            x1=float(x1),
                            y1=float(y1),
                            x2=float(x2),
                            y2=float(y2),
                            score=float(score or 0.0),
                            cls=int(cls or 0),
                        )
                    )
                except Exception:
                    # malformed det -> skip
                    continue

            out[int(fid)] = dets

    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", required=True)
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--out_dir", default="outputs/events")

    ap.add_argument("--camera_id", default="cam-sample")
    ap.add_argument("--search_id", default="search-sample")
    ap.add_argument("--priority", type=int, default=1, help="1=realtime, 2=history")

    ap.add_argument("--pre_ms", type=int, default=5000)
    ap.add_argument("--post_ms", type=int, default=5000)

    # event selector (legacy params kept for compatibility)
    ap.add_argument("--min_hits", type=int, default=5)
    ap.add_argument("--max_gap_ms", type=int, default=1200)

    # kept for CLI compatibility (not used in this meta-only flow)
    ap.add_argument("--text", default="a person")
    ap.add_argument("--text_filter", action="store_true")
    ap.add_argument("--clip_device", default="cuda")
    ap.add_argument("--clip_fp16", action="store_true")

    ap.add_argument("--gc_seconds", type=float, default=2.0)

    # NEW: dets injection (skip YOLO if provided)
    ap.add_argument(
        "--dets_jsonl",
        default=None,
        help="Optional det jsonl (realtime output). If set, YOLO is skipped.",
    )

    args = ap.parse_args()

    source_uri = args.uri
    native_fps = _get_native_fps(source_uri)

    src = FrameSource(SourceConfig(uri=source_uri), ScheduleConfig(target_fps=args.fps))

    det_map: dict[int, list[Det]] | None = None
    yolo: YoloRunner | None = None
    if args.dets_jsonl:
        det_map = _load_det_map_jsonl(args.dets_jsonl)
        print(f"[mode] using dets_jsonl, skip YOLO: {args.dets_jsonl}")
    else:
        yolo = YoloRunner(YoloConfig(conf=0.25, imgsz=640, device=None))

    bt = ByteTrackSV(ByteTrackConfig(fps=args.fps))
    sel = EventSelector(EventConfig(min_hits=args.min_hits, max_gap_ms=args.max_gap_ms))

    ring = RingBuffer(keep_ms=args.pre_ms)
    writer = EventClipWriter(
        ClipConfig(out_dir=args.out_dir, pre_ms=args.pre_ms, post_ms=args.post_ms, fps=args.fps)
    )

    ending: dict[str, int] = {}
    active_ids: set[str] = set()
    metas: dict[str, ClipMeta] = {}

    t0 = time.time()
    for pkt in src.packets():
        item = FrameItem(
            ts_ms=pkt.ts_ms,
            frame_id=pkt.frame_id,
            src_pos_msec=pkt.src_pos_msec,
            src_pos_frames=pkt.src_pos_frames,
            frame_bgr=pkt.frame_bgr,
        )
        ring.push(item)

        if det_map is not None:
            dets = det_map.get(pkt.frame_id, [])
        else:
            dets = yolo.detect_person(pkt.frame_bgr)  # type: ignore[union-attr]

        tracks = bt.update(dets)
        events = sel.update(pkt.ts_ms, tracks, match_scores=None)

        # write ongoing sessions
        for eid in list(active_ids):
            meta = metas.get(eid)
            if meta is not None:
                meta.source_end_frame_id = int(item.frame_id)
            writer.on_frame(eid, item)

        for e in events:
            if e.status == "START":
                pre_frames = ring.snapshot()

                meta = ClipMeta(
                    event_id=e.event_id,
                    track_id=e.track_id,
                    camera_id=args.camera_id,
                    search_id=args.search_id,
                    priority=int(args.priority),
                    start_ts_ms=e.start_ts_ms,
                    end_ts_ms=e.end_ts_ms,
                    pre_ms=args.pre_ms,
                    post_ms=args.post_ms,
                    reason=e.reason,
                    frames_seen=e.frames_seen,
                    x1=e.x1,
                    y1=e.y1,
                    x2=e.x2,
                    y2=e.y2,
                    score=e.score,
                    cls=e.cls,
                    source_uri=source_uri,
                    source_native_fps=native_fps,
                    source_start_frame_id=int(pkt.frame_id),
                    source_end_frame_id=int(pkt.frame_id),  # will be updated every frame
                )

                writer.on_start(meta, pre_frames)
                active_ids.add(e.event_id)
                metas[e.event_id] = meta
                print(
                    f"CLIP_START event_id={e.event_id} pre_frames={len(pre_frames)} out={args.out_dir}"
                )

            elif e.status == "END":
                ending[e.event_id] = e.end_ts_ms + args.post_ms
                print(
                    f"CLIP_END_REQUEST event_id={e.event_id} deadline_ts={ending[e.event_id]}"
                )

        # finalize if deadline passed
        for eid, dl in list(ending.items()):
            if pkt.ts_ms >= dl:
                writer.on_end(eid, [])
                active_ids.discard(eid)
                ending.pop(eid, None)
                metas.pop(eid, None)
                print(f"CLIP_FINALIZED event_id={eid}")

        if (time.time() - t0) >= args.seconds:
            break

    # flush remaining
    for eid in list(active_ids):
        writer.on_end(eid, [])
        metas.pop(eid, None)
        print(f"CLIP_FINALIZED event_id={eid} (flush)")

    print("DONE")


if __name__ == "__main__":
    main()
