from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Optional

from hw_ai.io.frame_source import FrameSource, SourceConfig
from hw_ai.io.scheduler import ScheduleConfig
from hw_ai.detect.yolo_runner import YoloConfig

import cv2

from .runtime import InferContext


@dataclass(frozen=True)
class RealtimeVideoInferConfig:
    seconds: float = 10.0
    fps: float = 5.0
    backend: str = "ultralytics"
    imgsz: int = 640
    conf: float = 0.25
    device: Optional[str] = None
    weights: str = "yolov8n.pt"
    engine_path: Optional[str] = None
    fp16: bool = True
    dla_core: Optional[int] = None


def _jsonable(x: Any) -> Any:
    try:
        from dataclasses import asdict as _asdict, is_dataclass
        if is_dataclass(x):
            return _asdict(x)
    except Exception:
        pass

    try:
        import numpy as np  # type: ignore
        if isinstance(x, (np.integer, np.floating)):
            return x.item()
        if isinstance(x, np.ndarray):
            return x.tolist()
    except Exception:
        pass

    if hasattr(x, "__dict__"):
        return {k: _jsonable(v) for k, v in dict(x.__dict__).items()}

    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]

    return x


def infer_video_realtime(
    cfg: RealtimeVideoInferConfig,
    uri: str,
    *,
    ctx: Optional[InferContext] = None,
    out_path: Path = Path("outputs/fed_results/realtime_video_results.jsonl"),
) -> Dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    src = FrameSource(
        SourceConfig(uri=uri),
        ScheduleConfig(target_fps=cfg.fps),
    )

    ycfg = YoloConfig(
        backend=cfg.backend,
        imgsz=cfg.imgsz,
        conf=cfg.conf,
        device=cfg.device,
        weights=cfg.weights,
        engine_path=cfg.engine_path,
        fp16=cfg.fp16,
        dla_core=cfg.dla_core,
    )

    owned = False
    if ctx is None:
        ctx = InferContext()
        owned = True

    try:
        yolo = ctx.get_yolo(ycfg)

        max_frames = max(1, int(cfg.seconds * cfg.fps))
        n_frames = 0
        n_dets = 0
        t0 = time.time()

        largest_conf = None # frame: bgr_img, dets: dets
        smallest_conf = None # frame: bgr_img, dets: dets

        with out_path.open("w", encoding="utf-8") as f:
            for pkt in src.packets():
                frame = getattr(pkt, "frame_bgr", None)
                if frame is None:
                    continue

                dets = yolo.detect_person(frame)
                dets_j = _jsonable(dets)

                if frame is not None:
                    scores = [d['score'] for d in dets_j]
                    if scores:
                        max_score = max(scores)

                        # [CASE 0] 애매한 데이터가 분포되어 있음
                        if any(0.3 < s < 0.8 for s in scores):
                            pass

                        # [CASE 1] 클린 데이터 (특정 탐지 결과가 0.8 이상인 확실한 사진)
                        elif any(s > 0.8 for s in scores) and (largest_conf is None or max_score > largest_conf['max_score']):
                            largest_conf = {"frame": frame.copy(), "dets": dets_j, "max_score": max_score}

                        # [CASE 2] 확실한 배경 (가장 높은 점수조차 0.3 미만인 경우)
                        elif smallest_conf is None or max_score < smallest_conf['max_score']:
                            smallest_conf = {"frame": frame.copy(), "dets": dets_j, "max_score": max_score}

                rec = {
                    "ok": True,
                    "pipeline": "realtime_video_yolo",
                    "uri": uri,
                    "ts_ms": int(time.time() * 1000),
                    "frame_id": getattr(pkt, "frame_id", None),
                    "src_pos_msec": getattr(pkt, "src_pos_msec", None),
                    "src_pos_frames": getattr(pkt, "src_pos_frames", None),
                    "dets": dets_j,
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

                try:
                    n_dets += len(dets) if dets is not None else 0
                except Exception:
                    pass

                n_frames += 1
                if n_frames >= max_frames:
                    break

        # 저장할 폴더 생성
        save_dir = "outputs/dataset"
        os.makedirs(save_dir, exist_ok=True)
        metadata_path = os.path.join(save_dir, "metadata.jsonl")

        # 1. 고품질 데이터(Positive) 저장
        if largest_conf is not None:
            t = int(time.time())
            img_name = f"pos_{t}.jpg"
            meta_record = {
                "timestamp": t,
                "img_path": img_name,
                "label_type": "positive",
                "max_score": largest_conf['max_score'],
                "dets": largest_conf['dets']
            }
            cv2.imwrite(os.path.join(save_dir, img_name), largest_conf['frame'])
            with open(metadata_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(meta_record, ensure_ascii=False) + "\n")
            print(f"Saved Positive Sample: {os.path.join(save_dir, img_name)}")

        # 2. 확실한 배경(Negative) 저장
        if smallest_conf is not None:
            t = int(time.time())
            img_name = f"neg_{t}.jpg"
            meta_record = {
                "timestamp": t,
                "img_path": img_name,
                "label_type": "negative",
                "max_score": smallest_conf['max_score'],
                "dets": smallest_conf['dets']
            }
            cv2.imwrite(os.path.join(save_dir, img_name), smallest_conf['frame'])
            with open(metadata_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(meta_record, ensure_ascii=False) + "\n")
            print(f"Saved Negative Sample: {os.path.join(save_dir, img_name)}")

        return {
            "ok": True,
            "pipeline": "realtime_video_yolo",
            "uri": uri,
            "cfg": asdict(cfg),
            "num_frames": n_frames,
            "num_dets_total": n_dets,
            "out_path": str(out_path),
            "elapsed_ms": int((time.time() - t0) * 1000),
        }

    finally:
        if owned and ctx is not None:
            ctx.close()
