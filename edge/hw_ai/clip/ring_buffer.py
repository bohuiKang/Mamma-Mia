from __future__ import annotations
from dataclasses import dataclass
from collections import deque
from typing import Deque, List, Tuple

import numpy as np

@dataclass
class FrameItem:
    ts_ms: int
    frame_id: int
    src_pos_msec: int = -1
    src_pos_frames: int = -1
    frame_bgr: np.ndarray = None

class RingBuffer:
    """
    Keep last N milliseconds of frames.
    """
    def __init__(self, keep_ms: int):
        self.keep_ms = int(keep_ms)
        self.q: Deque[FrameItem] = deque()

    def push(self, item: FrameItem) -> None:
        self.q.append(item)
        self._trim(item.ts_ms)

    def _trim(self, now_ms: int) -> None:
        cutoff = now_ms - self.keep_ms
        while self.q and self.q[0].ts_ms < cutoff:
            self.q.popleft()

    def snapshot(self) -> List[FrameItem]:
        return list(self.q)
