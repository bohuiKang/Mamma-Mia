from __future__ import annotations
from dataclasses import dataclass
from typing import List

@dataclass
class Track:
    track_id: int
    x1: float
    y1: float
    x2: float
    y2: float
    score: float
    cls: int

Tracks = List[Track]
