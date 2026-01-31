from __future__ import annotations

from dataclasses import asdict
from typing import Optional, Dict, Any

from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig


class InferContext:
    """
    Process-lifetime cache container.

    Goal:
      - repeated calls do NOT reload models unless caller discards this context
      - caller can control lifetime: with InferContext() as ctx: ...
    """

    def __init__(self) -> None:
        self._yolo: Optional[YoloRunner] = None
        self._yolo_sig: Optional[Dict[str, Any]] = None

    # ---- context manager ----
    def __enter__(self) -> "InferContext":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        # best-effort release hooks (if runners provide them later)
        self._yolo = None
        self._yolo_sig = None

    # ---- YOLO cache ----
    def get_yolo(self, cfg: YoloConfig) -> YoloRunner:
        sig = asdict(cfg)

        if self._yolo is not None and self._yolo_sig == sig:
            return self._yolo

        print("[InferContext] loading YOLO model")
        self._yolo = YoloRunner(cfg)
        self._yolo_sig = sig
        return self._yolo
