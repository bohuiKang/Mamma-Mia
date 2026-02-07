from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Dict, Any, List

import re
import time
import cv2
from datetime import datetime

from hw_ai.detect.types import Det  # dict -> Det 복원용
from hw_ai.track.bytetrack_sv import ByteTrackSV, ByteTrackConfig
from hw_ai.event.event_selector import EventSelector, EventConfig

from hw_ai.clip.ring_buffer import RingBuffer, FrameItem
from hw_ai.clip.clip_writer import ClipConfig, ClipMeta, EventClipWriter

from hw_ai.vision.clip_matcher import ClipMatcher, ClipConfig as ClipModelConfig
from hw_ai.vision.track_text_scorer import TrackTextScorer


def _get_native_fps(uri: str) -> float:
    cap = cv2.VideoCapture(uri)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    cap.release()
    return fps if fps > 0 else 30.0


def _cap_read_at(cap: cv2.VideoCapture, pos_frames: int) -> Optional[tuple[int, int, Any]]:
    """
    Seek to pos_frames (best-effort) and read a frame.
    Return (pos_msec, pos_frames, frame_bgr) or None on failure.
    """
    try:
        if pos_frames >= 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, float(pos_frames))
    except Exception:
        pass

    ok, frame = cap.read()
    if not ok or frame is None:
        return None

    pos_msec = int(cap.get(cv2.CAP_PROP_POS_MSEC) or -1)
    cur_frames = int(cap.get(cv2.CAP_PROP_POS_FRAMES) or pos_frames)
    return (pos_msec, cur_frames, frame)


def _to_det_list(dets_any: Any) -> List[Det]:
    """
    Accept:
      - List[Det]
      - List[dict] with keys: x1,y1,x2,y2,score,cls
      - None / empty
    Return: List[Det]
    """
    if not dets_any:
        return []

    # already Det-like (has x1 attr)
    try:
        first = dets_any[0]
        if hasattr(first, "x1"):
            return list(dets_any)
    except Exception:
        pass

    out: List[Det] = []
    if isinstance(dets_any, list):
        for d in dets_any:
            if isinstance(d, dict):
                out.append(
                    Det(
                        x1=float(d.get("x1", 0.0)),
                        y1=float(d.get("y1", 0.0)),
                        x2=float(d.get("x2", 0.0)),
                        y2=float(d.get("y2", 0.0)),
                        score=float(d.get("score", 0.0)),
                        cls=int(d.get("cls", 0)),
                        xywhn_x=float(d.get("xywhn_x", 0.0)),
                        xywhn_y=float(d.get("xywhn_y", 0.0)),
                        xywhn_w=float(d.get("xywhn_w", 0.0)),
                        xywhn_h=float(d.get("xywhn_h", 0.0)),
                    )
                )
    return out


def _parse_segment_start_epoch_ms_from_uri(uri: str) -> Optional[int]:
    """
    Parse '20260206T220947+0900' from uri like: seg_20260206T220947+0900_00009.mp4
    Return epoch ms or None if not found.
    """
    m = re.search(r"(\d{8}T\d{6}\+\d{4})", str(uri))
    if not m:
        return None
    dt = datetime.strptime(m.group(1), "%Y%m%dT%H%M%S%z")
    return int(dt.timestamp() * 1000)


@dataclass(frozen=True)
class OfflineMetaOnlyConfig:
    # runtime control
    seconds: float = 12.0
    fps: float = 10.0
    out_dir: str = "outputs/events"

    # meta
    cctv_id: str = "cam-sample"
    search_id: str = "search-sample"
    priority: int = 1  # 1=realtime, 2=history

    # clip window
    pre_ms: int = 5000
    post_ms: int = 5000

    # event selector (legacy config kept)
    min_hits: int = 5
    max_gap_ms: int = 1200


def run_offline_meta_only_from_jsonl(
    *,
    uri: str,
    dets_jsonl: str,
    cfg: OfflineMetaOnlyConfig,
    raw_text: str,
    event_id: Optional[int] = 0,
) -> Dict[str, Any]:
    native_fps = _get_native_fps(uri)

    bt = ByteTrackSV(ByteTrackConfig(fps=float(cfg.fps)))
    sel = EventSelector(EventConfig(min_hits=int(cfg.min_hits), max_gap_ms=int(cfg.max_gap_ms)))

    q = (raw_text or "").strip()
    use_text = (q != "")
    clipm = None
    txts = None
    scorer = None
    if use_text:
        clipm = ClipMatcher(ClipModelConfig())
        clipm.warmup()
        txts = [q]
        scorer = TrackTextScorer()

    ring = RingBuffer(keep_ms=int(cfg.pre_ms))
    writer = EventClipWriter(
        ClipConfig(out_dir=str(cfg.out_dir), pre_ms=int(cfg.pre_ms), post_ms=int(cfg.post_ms), fps=float(cfg.fps))
    )

    ending: dict[str, int] = {}
    active_ids: set[str] = set()

    cap = cv2.VideoCapture(uri)
    if not cap.isOpened():
        raise RuntimeError(f"failed to open video: {uri}")

    max_frames = max(1, int(float(cfg.seconds) * float(cfg.fps)))
    base_ts = None
    last_ts = -1
    step_ms = int(1000.0 / float(cfg.fps))

    # ✅ wall-clock anchor (epoch ms) from filename
    seg_start_epoch_ms = _parse_segment_start_epoch_ms_from_uri(uri)

    n_frames = 0
    n_events = 0
    t0 = time.time()

    try:
        print(
            f"[open_jsonl] dets_jsonl={dets_jsonl} uri={uri} out_dir={cfg.out_dir} fps={cfg.fps} seconds={cfg.seconds}",
            flush=True,
        )
        print(f"[time_anchor] seg_start_epoch_ms={seg_start_epoch_ms}", flush=True)

        from pathlib import Path as _P
        _jp = _P(str(dets_jsonl))
        print(f"[open_jsonl] exists={_jp.exists()} size={_jp.stat().st_size if _jp.exists() else None}", flush=True)

        with open(dets_jsonl, "r", encoding="utf-8") as f:
            for idx, line in enumerate(f):
                if not line.strip():
                    continue
                if n_frames >= max_frames:
                    break

                import json
                rec = json.loads(line)

                pos_frames = int(rec.get("src_pos_frames", -1) or -1)
                pos_msec = int(rec.get("src_pos_msec", -1) or -1)

                got = _cap_read_at(cap, pos_frames)
                if got is None:
                    break
                cap_pos_msec, cap_pos_frames, frame_bgr = got

                # --- timeline source (priority) ---
                # 1) jsonl epoch ts_ms (가장 신뢰, OpenCV POS_MSEC 이슈 회피)
                # 2) jsonl src_pos_msec
                # 3) fallback: idx 기반 (단조 증가 보장)
                rec_epoch = rec.get("ts_ms", None)
                if rec_epoch is not None:
                    raw_ts = int(rec_epoch)
                    if base_ts is None:
                        base_ts = raw_ts
                    ts_ms = int(raw_ts - base_ts)
                else:
                    raw_ts = pos_msec if pos_msec >= 0 else int(cap_pos_msec)
                    if raw_ts < 0:
                        raw_ts = int(idx * step_ms)
                    if base_ts is None:
                        base_ts = raw_ts
                    ts_ms = int(raw_ts - base_ts)

                # 단조 증가 보장
                if ts_ms < last_ts:
                    ts_ms = last_ts
                last_ts = ts_ms

                item = FrameItem(
                    ts_ms=ts_ms,
                    frame_id=int(rec.get("frame_id", idx) or idx),
                    src_pos_msec=pos_msec if pos_msec >= 0 else int(cap_pos_msec),
                    src_pos_frames=pos_frames if pos_frames >= 0 else int(cap_pos_frames),
                    frame_bgr=frame_bgr,
                )
                ring.push(item)

                dets_any = rec.get("dets", None)
                dets = _to_det_list(dets_any)
                tracks = bt.update(dets)

                match_scores = None
                if use_text and clipm is not None and txts is not None and scorer is not None:
                    ms: Dict[int, float] = {}
                    for t in tracks:
                        tid = int(getattr(t, "track_id", -1) or -1)
                        if tid < 0:
                            continue

                        x1 = int(max(0, getattr(t, "x1", 0.0)))
                        y1 = int(max(0, getattr(t, "y1", 0.0)))
                        x2 = int(min(frame_bgr.shape[1], getattr(t, "x2", 0.0)))
                        y2 = int(min(frame_bgr.shape[0], getattr(t, "y2", 0.0)))
                        if x2 <= x1 or y2 <= y1:
                            continue

                        crop = frame_bgr[y1:y2, x1:x2]
                        try:
                            _, raw = clipm.best(crop, txts)
                        except Exception:
                            continue

                        st = scorer.update(tid, float(raw))
                        ms[tid] = float(st.match_score)

                        print(
                            f"[score] ts_ms={ts_ms} frame={idx} track={tid} "
                            f"raw={float(raw):.3f} ema={float(st.match_score):.3f}"
                        )

                    scorer.gc()
                    match_scores = ms

                events = sel.update(ts_ms, tracks, match_scores=match_scores, event_id=event_id)

                for eid in list(active_ids):
                    writer.on_frame(eid, item)

                for e in events:
                    if e.status == "START":
                        pre_frames = ring.snapshot()

                        # ✅ meta wall-clock (epoch ms): anchor + relative
                        if seg_start_epoch_ms is None:
                            # cannot manufacture epoch without anchor
                            start_epoch_ms = int(e.start_ts_ms)
                            end_epoch_ms = int(e.end_ts_ms)
                        else:
                            start_epoch_ms = int(seg_start_epoch_ms + int(e.start_ts_ms))
                            end_epoch_ms = int(seg_start_epoch_ms + int(e.end_ts_ms))

                        meta = ClipMeta(
                            event_id=e.event_id,
                            track_id=e.track_id,
                            cctv_id=str(cfg.cctv_id),
                            search_id=str(cfg.search_id),
                            priority=int(cfg.priority),
                            start_ts_ms=start_epoch_ms,
                            end_ts_ms=end_epoch_ms,
                            pre_ms=int(cfg.pre_ms),
                            post_ms=int(cfg.post_ms),
                            reason=e.reason,
                            frames_seen=e.frames_seen,
                            x1=e.x1,
                            y1=e.y1,
                            x2=e.x2,
                            y2=e.y2,
                            score=e.score,
                            cls=e.cls,
                            bbox=[float(e.x1), float(e.y1), float(e.x2), float(e.y2)],
                            edge_score=float(e.score),
                            complete=True,
                            source_path=str(uri),
                            source_native_fps=float(native_fps),
                            source_start_frame_id=int(item.frame_id),
                            source_end_frame_id=int(item.frame_id),
                            raw_text=str(raw_text or ""),
                            text_filter_enabled=((raw_text or "").strip() != ""),
                            text_raw=float((match_scores or {}).get(int(e.track_id), 0.0)) if use_text else 0.0,
                            text_ema=float((match_scores or {}).get(int(e.track_id), 0.0)) if use_text else 0.0,
                            text_passed=bool(
                                use_text
                                and float((match_scores or {}).get(int(e.track_id), 0.0)) >= sel.cfg.match_threshold
                            ),
                        )

                        writer.on_start(meta, pre_frames)
                        active_ids.add(e.event_id)
                        n_events += 1

                    elif e.status == "END":
                        ending[e.event_id] = int(e.end_ts_ms) + int(cfg.post_ms)
                        n_events += 1

                for eid, dl in list(ending.items()):
                    if ts_ms >= dl:
                        writer.on_end(eid, [])
                        active_ids.discard(eid)
                        ending.pop(eid, None)

                n_frames += 1

    finally:
        for eid in list(active_ids):
            try:
                writer.on_end(eid, [])
            except Exception:
                pass
        cap.release()

    return {
        "ok": True,
        "pipeline": "offline_meta_only_from_jsonl",
        "uri": str(uri),
        "dets_jsonl": str(dets_jsonl),
        "cfg": {
            "seconds": float(cfg.seconds),
            "fps": float(cfg.fps),
            "out_dir": str(cfg.out_dir),
            "cctv_id": str(cfg.cctv_id),
            "search_id": str(cfg.search_id),
            "priority": int(cfg.priority),
            "pre_ms": int(cfg.pre_ms),
            "post_ms": int(cfg.post_ms),
            "min_hits": int(cfg.min_hits),
            "max_gap_ms": int(cfg.max_gap_ms),
        },
        "num_frames": int(n_frames),
        "num_events": int(n_events),
        "elapsed_ms": int((time.time() - t0) * 1000),
        "out_dir": str(cfg.out_dir),
    }
