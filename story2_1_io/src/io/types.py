from __future__ import annotations
from dataclasses import dataclass
import numpy as np

@dataclass
class FramePacket:
    ts_ms: int          # monotonic timestamp (ms)
    frame_id: int       # sequential id (read order)
    frame_bgr: np.ndarray
