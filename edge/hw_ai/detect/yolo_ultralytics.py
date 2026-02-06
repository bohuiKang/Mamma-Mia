from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, List

import numpy as np

from .types import Det, Detections

from hw_ai.models.ensure import ensure_yolo_weights

@dataclass
class YoloUltralyticsConfig:
    weights: str = "yolov8n.pt"   # 자동 다운로드됨
    imgsz: int = 640
    conf: float = 0.25
    device: Optional[str] = None  # None이면 ultralytics가 자동 선택

class YoloUltralytics:
    """
    Windows smoke용: ultralytics YOLOv8 wrapper.
    - 입력: frame_bgr (np.ndarray HxWx3)
    - 출력: person detections (COCO class 0)
    """
    def __init__(self, cfg: YoloUltralyticsConfig):
        from ultralytics import YOLO  # import here to keep deps local
        self.cfg = cfg
        cfg.weights = ensure_yolo_weights(cfg.weights)
        self.model = YOLO(cfg.weights)

    def detect_person(self, frame_bgr: np.ndarray) -> Detections:
        # Ultralytics는 numpy array 입력 가능. BGR/RGB 크게 민감하지 않지만, 일관성을 위해 RGB로 변환.
        frame_rgb = frame_bgr[:, :, ::-1]

        results = self.model.predict(
            source=frame_rgb,
            imgsz=self.cfg.imgsz,
            conf=self.cfg.conf,
            classes=[0],          # person only (COCO)
            device=self.cfg.device,
            verbose=False
        )

        dets: List[Det] = []
        if not results:
            return dets

        r0 = results[0]
        if r0.boxes is None:
            return dets

        boxes = r0.boxes
        # xyxy: (N,4), conf:(N,), cls:(N,)
        xyxy = boxes.xyxy.cpu().numpy() if hasattr(boxes.xyxy, "cpu") else np.asarray(boxes.xyxy)
        xywhn = boxes.xywhn.cpu().numpy() if hasattr(boxes.xywhn, "cpu") else np.asarray(boxes.xywhn)
        conf = boxes.conf.cpu().numpy() if hasattr(boxes.conf, "cpu") else np.asarray(boxes.conf)
        cls  = boxes.cls.cpu().numpy()  if hasattr(boxes.cls,  "cpu") else np.asarray(boxes.cls)

        for (x1, y1, x2, y2), (xywhn_x, xywhn_y, xywhn_w, xywhn_h), s, c in zip(xyxy, xywhn, conf, cls):
            dets.append(
                Det(float(x1), float(y1), float(x2), float(y2),
                    float(xywhn_x), float(xywhn_y), float(xywhn_w), float(xywhn_h),
                    float(s), int(c)
                )
            )

        return dets
