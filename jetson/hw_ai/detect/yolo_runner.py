from __future__ import annotations
from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np

from .types import Detections
from .yolo_ultralytics import YoloUltralytics, YoloUltralyticsConfig

Backend = Literal["ultralytics", "tensorrt"]

@dataclass
class YoloConfig:
    backend: Backend = "ultralytics"

    # common
    imgsz: int = 640
    conf: float = 0.25

    # ultralytics
    device: Optional[str] = None      # e.g. "cpu", "cuda:0"
    weights: str = "yolov8n.pt"

    # tensorrt (jetson)
    engine_path: Optional[str] = None # e.g. "models/yolo_person.engine"
    fp16: bool = True
    dla_core: Optional[int] = None

class YoloRunner:
    def __init__(self, cfg: YoloConfig):
        self.cfg = cfg

        if cfg.backend == "ultralytics":
            self.impl = YoloUltralytics(YoloUltralyticsConfig(
                weights=cfg.weights, imgsz=cfg.imgsz, conf=cfg.conf, device=cfg.device
            ))
            return

        if cfg.backend == "tensorrt":
            if not cfg.engine_path:
                raise ValueError("engine_path is required for tensorrt backend")

            # NOTE: import only when tensorrt is selected (so Windows smoke is safe)
            from .yolo_tensorrt_stub import YoloTensorRT, YoloTensorRTConfig

            self.impl = YoloTensorRT(YoloTensorRTConfig(
                engine_path=cfg.engine_path,
                imgsz=cfg.imgsz,
                conf=cfg.conf,
                fp16=cfg.fp16,
                dla_core=cfg.dla_core,
            ))
            return

        raise ValueError(f"Unsupported backend: {cfg.backend}")

    def detect_person(self, frame_bgr: np.ndarray) -> Detections:
        return self.impl.detect_person(frame_bgr)
