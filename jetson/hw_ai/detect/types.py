from __future__ import annotations
from dataclasses import dataclass
from typing import List

@dataclass
class Det:
    x1: float
    y1: float
    x2: float
    y2: float
    xywhn_x: float
    xywhn_y: float
    xywhn_w: float
    xywhn_h: float
    score: float
    cls: int

Detections = List[Det]
