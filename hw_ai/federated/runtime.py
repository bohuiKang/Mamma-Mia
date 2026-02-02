from __future__ import annotations

from dataclasses import asdict
from typing import Optional, Dict, Any
import gc

import torch

from hw_ai.detect.yolo_runner import YoloRunner, YoloConfig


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
        self._clip = None
        self._clip_sig = None

    # ---- context manager ----
    def __enter__(self) -> "InferContext":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def close(self) -> None:
        # best-effort release hooks (if runners provide them later)
        if self._yolo is not None:
            del self._yolo
            del self._yolo_sig
            self._yolo = None
            self._yolo_sig = None

        if self._clip is not None:
            del self._clip
            del self._clip_sig
            self._clip = None
            self._clip_sig = None

        gc.collect()
        torch.cuda.empty_cache()

    # ---- YOLO cache ----
    def get_yolo(self, cfg: YoloConfig) -> YoloRunner:
        sig = asdict(cfg)

        if self._yolo is not None and self._yolo_sig == sig:
            return self._yolo

        print("[InferContext] loading YOLO model")
        self._yolo = YoloRunner(cfg)
        self._yolo_sig = sig
        return self._yolo
    
    # ---- CLIP cache ----
    def get_CLIP(self, cfg):
        pass
