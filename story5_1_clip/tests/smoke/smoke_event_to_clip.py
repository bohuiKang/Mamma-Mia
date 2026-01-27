from __future__ import annotations

import argparse
import time
import cv2
import numpy as np

from story2_1_io.src.io.frame_source import FrameSource, SourceConfig
from story2_1_io.src.io.scheduler import ScheduleConfig
from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig
from story2_3_track.src.track.bytetrack_sv import ByteTrackSV, ByteTrackConfig
from story2_4_event.src.event.event_selector import EventSelector, EventConfig

from story3_2_clip.src.vision.clip_matcher import ClipMatcher, ClipConfig as ClipModelConfig
from story3_3_match.src.match.track_text_scorer import TrackTextScorer

from story5_1_clip.src.clip.ring_buffer import RingBuffer, FrameItem
from story5_1_clip.src.clip.clip_writer import ClipConfig, ClipMeta, EventClipWriter

def _get_native_fps(uri: str) -> float:
    cap = cv2.VideoCapture(uri)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    cap.release()
    return fps if fps > 0 else 30.0

def _crop_bgr(frame_bgr: "np.ndarray", x1: float, y1: float, x2: float, y2: float, pad: float = 0.08) -> "np.ndarray":
    h, w = frame_bgr.shape[:2]
    bw = max(1.0, x2 - x1)
    bh = max(1.0, y2 - y1)
    x1 -= bw * pad
    x2 += bw * pad
    y1 -= bh * pad
    y2 += bh * pad

    ix1 = int(max(0, min(w - 1, round(x1))))
    iy1 = int(max(0, min(h - 1, round(y1))))
    ix2 = int(max(0, min(w, round(x2))))
    iy2 = int(max(0, min(h, round(y2))))

    if ix2 <= ix1 or iy2 <= iy1:
        return frame_bgr[0:1, 0:1].copy()
    return frame_bgr[iy1:iy2, ix1:ix2].copy()


def _score_one(clip: ClipMatcher, crop_bgr: "np.ndarray", txt_feat) -> float:
    img_feat = clip.encode_image(crop_bgr)  # [1, D]
    sim = (img_feat @ txt_feat.T).squeeze(0).item()
    return float(sim)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", required=True)
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--out_dir", default="outputs/events")

    ap.add_argument("--pre_ms", type=int, default=5000)
    ap.add_argument("--post_ms", type=int, default=5000)

    # event selector
    ap.add_argument("--min_hits", type=int, default=5)
    ap.add_argument("--max_gap_ms", type=int, default=1200)

    # text matching (story 3-3)
    ap.add_argument("--text", default="a person")
    ap.add_argument("--camera_id", type=str, required=True)
    ap.add_argument("--text_filter", action="store_true", help="enable text-based gating before event selection")
    ap.add_argument("--clip_device", default="cuda")
    ap.add_argument("--clip_fp16", action="store_true", help="use fp16 on cuda")

    ap.add_argument("--alpha", type=float, default=0.6)
    ap.add_argument("--thr_raw", type=float, default=0.20)
    ap.add_argument("--thr_ema", type=float, default=0.22)
    ap.add_argument("--hit_N", type=int, default=2)
    ap.add_argument("--top_k", type=int, default=3)
    ap.add_argument("--gc_seconds", type=float, default=2.0)

    args = ap.parse_args()

    source_uri = args.uri
    native_fps = _get_native_fps(source_uri)

    src = FrameSource(SourceConfig(uri=source_uri), ScheduleConfig(target_fps=args.fps))
    yolo = YoloRunner(YoloConfig(conf=0.25, imgsz=640, device=None))
    bt = ByteTrackSV(ByteTrackConfig(fps=args.fps))
    sel = EventSelector(EventConfig(min_hits=args.min_hits, max_gap_ms=args.max_gap_ms))

    # story 3-3: CLIP matcher + track-level smoothing
    clip = ClipMatcher(ClipModelConfig(device=args.clip_device, fp16=bool(args.clip_fp16)))
    clip.warmup()
    txt_feat = clip.encode_text([args.text])  # cache text embedding

    scorer = TrackTextScorer(
        alpha=args.alpha,
        thr_raw=args.thr_raw,
        thr_ema=args.thr_ema,
        hit_N=args.hit_N,
        top_k=args.top_k,
        gc_seconds=args.gc_seconds,
    )

    ring = RingBuffer(keep_ms=args.pre_ms)
    writer = EventClipWriter(ClipConfig(out_dir=args.out_dir, pre_ms=args.pre_ms, post_ms=args.post_ms, fps=args.fps))

    # event_id -> end_deadline_ts_ms
    ending: dict[str, int] = {}
    active_ids: set[str] = set()

    # event_id -> source frame ids (for rebuild window computation)
    # store start/end in SOURCE frame index space
    src_start_fid: dict[str, int] = {}
    src_end_fid: dict[str, int] = {}

    t0 = time.time()
    for pkt in src.packets():
        item = FrameItem(
            ts_ms=pkt.ts_ms,
            frame_id=pkt.frame_id,
            src_pos_msec=pkt.src_pos_msec,
            src_pos_frames=pkt.src_pos_frames,
            frame_bgr=pkt.frame_bgr
        )
        ring.push(item)

        dets = yolo.detect_person(pkt.frame_bgr)
        tracks = bt.update(dets)

        # story 3-3: update per-track CLIP scores
        now_s = pkt.ts_ms / 1000.0
        for t in tracks:
            crop = _crop_bgr(pkt.frame_bgr, t.x1, t.y1, t.x2, t.y2, pad=0.08)
            raw = _score_one(clip, crop, txt_feat)
            scorer.update(t.track_id, raw, now_ts=now_s)
        scorer.gc(now_ts=now_s)

        # optional: gate event selection by text match
        if args.text_filter:
            cand_ids = [t.track_id for t in tracks]
            keep_ids = set(scorer.select_topk_matches(cand_ids))

            # debug: print why pass / fail
            for tid in cand_ids:
                snap = scorer.get_snapshot(tid)
                raw = snap.get("raw", 0.0)
                ema = snap.get("ema", 0.0)
                hit = snap.get("hit", 0)

                if tid in keep_ids:
                    reason = "topk"
                    passed = True
                else:
                    if ema < scorer.thr_ema:
                        reason = "below_ema"
                    elif raw < scorer.thr_raw:
                        reason = "below_raw"
                    elif hit < scorer.hit_N:
                        reason = "low_hit"
                    else:
                        reason = "ranked_out"
                    passed = False

                print(
                    f"[TEXT] ts={pkt.ts_ms} track={tid} "
                    f"raw={raw:.3f} ema={ema:.3f} hit={hit} "
                    f"pass={passed} ({reason})"
                )

            tracks = [t for t in tracks if t.track_id in keep_ids]

        events = sel.update(pkt.ts_ms, tracks)

        # write ongoing sessions
        for eid in list(active_ids):
            writer.on_frame(eid, item)

        for e in events:
            if e.status == "START":
                pre_frames = ring.snapshot()

                # source frame range (event start): use first frame of pre snapshot if exists
                if pre_frames:
                    start_fid = int(pre_frames[0].frame_id)
                else:
                    start_fid = int(pkt.frame_id)

                src_start_fid[e.event_id] = start_fid

                meta = ClipMeta(
                    camera_id=args.camera_id,
                    event_id=e.event_id,
                    track_id=e.track_id,
                    start_ts_ms=e.start_ts_ms,
                    end_ts_ms=e.end_ts_ms,
                    pre_ms=args.pre_ms,
                    post_ms=args.post_ms,
                    reason=e.reason,
                    frames_seen=e.frames_seen,
                    x1=e.x1, y1=e.y1, x2=e.x2, y2=e.y2,
                    score=e.score, cls=e.cls,
                    source_uri=source_uri,
                    source_native_fps=native_fps,
                    source_start_frame_id=int(pkt.frame_id),
                    source_end_frame_id=int(pkt.frame_id),
                )

                writer.on_start(meta, pre_frames)
                active_ids.add(e.event_id)
                print(f"CLIP_START event_id={e.event_id} pre_frames={len(pre_frames)} out={args.out_dir}")

            elif e.status == "END":
                # update story 3-3 stats into meta (best-effort)
                sess = writer.active.get(e.event_id)
                if sess is not None:
                    snap = scorer.get_snapshot(e.track_id)
                    sess.meta.text_query = args.text
                    sess.meta.text_filter_enabled = bool(args.text_filter)
                    sess.meta.text_raw = float(snap.get('raw', 0.0))
                    sess.meta.text_ema = float(snap.get('ema', 0.0))
                    sess.meta.text_hit = int(snap.get('hit', 0))
                    if args.text_filter:
                        sess.meta.text_passed = (e.track_id in set(scorer.select_topk_matches([e.track_id])))

                ending[e.event_id] = e.end_ts_ms + args.post_ms
                src_end_fid[e.event_id] = int(pkt.frame_id)
                print(f"CLIP_END_REQUEST event_id={e.event_id} deadline_ts={ending[e.event_id]}")

        # finalize if deadline passed
        for eid, dl in list(ending.items()):
            if pkt.ts_ms >= dl:
                # end frame id (source index)
                end_fid = int(pkt.frame_id)
                src_end_fid[eid] = end_fid

                # we already streamed frames via on_frame; just finalize
                writer.on_end(eid, [])

                active_ids.discard(eid)
                ending.pop(eid, None)

                print(f"CLIP_FINALIZED event_id={eid}")

        if (time.time() - t0) >= args.seconds:
            break

    # flush remaining
    for eid in list(active_ids):
        writer.on_end(eid, [])
        print(f"CLIP_FINALIZED event_id={eid} (flush)")

    print("DONE")

if __name__ == "__main__":
    main()
