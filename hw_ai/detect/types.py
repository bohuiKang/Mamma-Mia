from __future__ import annotations
from dataclasses import dataclass
from typing import List

@dataclass
class Det:
    x1: float
    y1: float
    x2: float
    y2: float
    score: float
    cls: int

Detections = List[Det]
