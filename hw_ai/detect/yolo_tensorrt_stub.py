from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import numpy as np

from .types import Detections

@dataclass
class YoloTensorRTConfig:
    engine_path: str                 # e.g. "models/yolo_person.engine"
    imgsz: int = 640
    conf: float = 0.25
    device: str = "cuda:0"           # Jetson에서는 "cuda:0" 고정 생각
    fp16: bool = True
    dla_core: Optional[int] = None   # Jetson DLA 쓰면 0/1, 아니면 None

class YoloTensorRT:
    """
    TensorRT backend placeholder.
    - Windows에서는 TensorRT 파이썬 바인딩이 없을 수 있으니, 선택했을 때만 import/실행되게 한다.
    - Jetson에서 실제 구현으로 교체/확장하면 된다.
    """
    def __init__(self, cfg: YoloTensorRTConfig):
        self.cfg = cfg
        raise NotImplementedError(
            "TensorRT backend is a stub for now. "
            "Implement this on Jetson once engine/ONNX plan is decided."
        )

    def detect_person(self, frame_bgr: np.ndarray) -> Detections:
        raise NotImplementedError("TensorRT backend not implemented yet")
