from __future__ import annotations

import sys
from pathlib import Path
# allow running without installing packages
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import time
from typing import Optional

import numpy as np

from story2_1_io.src.io.frame_source import FrameSource, SourceConfig
from story2_1_io.src.io.scheduler import ScheduleConfig

from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig

from story2_3_track.src.track.bytetrack_sv import ByteTrackSV, ByteTrackConfig
from story2_3_track.src.track.types import Track, Tracks

from story3_2_clip.src.vision.clip_matcher import ClipMatcher, ClipConfig
from story3_3_match.src.match.track_text_scorer import TrackTextScorer


def crop_bgr(frame_bgr: np.ndarray, t: Track, pad: float = 0.08) -> np.ndarray:
    h, w = frame_bgr.shape[:2]
    x1, y1, x2, y2 = t.x1, t.y1, t.x2, t.y2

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


def score_one(clip: ClipMatcher, crop: np.ndarray, txt_feat) -> float:
    img_feat = clip.encode_image(crop)  # [1, D]
    sim = (img_feat @ txt_feat.T).squeeze(0).item()
    return float(sim)


def main():
    src = SourceConfig(uri="assets/sample.mp4", reconnect=False)
    sch = ScheduleConfig(target_fps=10)
    fs = FrameSource(src, sch)

    yolo = YoloRunner(YoloConfig(
        backend="ultralytics",
        weights="yolov8n.pt",
        device="cuda",
        imgsz=640,
        conf=0.25,
    ))
    bt = ByteTrackSV(ByteTrackConfig(fps=30.0))

    clip = ClipMatcher(ClipConfig(device="cuda", fp16=True))
    clip.warmup()

    query = "a person"
    txt_feat = clip.encode_text([query])  # 캐시

    scorer = TrackTextScorer(alpha=0.6, thr_raw=0.20, thr_ema=0.22, hit_N=2, top_k=3, gc_seconds=2.0)

    print("[smoke 3-3] start")
    n = 0
    for pkt in fs.packets():
        frame = pkt.frame_bgr

        dets = yolo.detect_person(frame)     # Detections
        tracks: Tracks = bt.update(dets) # List[Det]로 변환된 리스트가 필요할 수도 있음

        # NOTE:
        # - bt.update()는 List[Det]를 받음.
        # - yolo.detect_person()은 Detections를 리턴함.
        # 따라서 여기서 Detections -> List[Det]로 변환이 필요하면
        # story2_2_yolo/src/yolo/types.py를 보고 1줄로 맞춰야 함.

        now_s = pkt.ts_ms / 1000.0

        for t in tracks:
            crop = crop_bgr(frame, t)
            raw = score_one(clip, crop, txt_feat)
            scorer.update(t.track_id, raw, now_ts=now_s)

        scorer.gc(now_ts=now_s)

        top = scorer.select_topk_matches([t.track_id for t in tracks])
        if top:
            info = []
            for tid in top:
                st = scorer.get_state(tid)
                if st:
                    info.append(f"{tid}(ema={st.ema:.3f},hit={st.hit_streak},raw={st.last_raw:.3f})")
            print(f"ts={pkt.ts_ms} frame={pkt.frame_id} TOP: " + ", ".join(info))

        n += 1
        if n >= 120:
            break

    print("[smoke 3-3] done")


if __name__ == "__main__":
    main()
