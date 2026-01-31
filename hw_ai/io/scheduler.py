from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Optional

@dataclass
class ScheduleConfig:
    target_fps: Optional[float] = 5.0     # None이면 fps 스케줄링 off
    every_n_frames: Optional[int] = None  # None이면 frame-based 스케줄링 off

class FrameScheduler:
    """
    Decide whether to emit the current frame.
    - If every_n_frames is set: emit on frame_idx % n == 0
    - Else if target_fps is set: emit based on monotonic time
    """
    def __init__(self, cfg: ScheduleConfig):
        self.cfg = cfg
        self._next_emit_t: Optional[float] = None

        if cfg.every_n_frames is not None and cfg.every_n_frames <= 0:
            raise ValueError("every_n_frames must be >= 1")

        if cfg.target_fps is not None and cfg.target_fps <= 0:
            raise ValueError("target_fps must be > 0")

    def should_emit(self, frame_idx: int) -> bool:
        if self.cfg.every_n_frames is not None:
            return (frame_idx % self.cfg.every_n_frames) == 0

        if self.cfg.target_fps is None:
            return True

        now = time.monotonic()
        if self._next_emit_t is None:
            self._next_emit_t = now
            return True

        if now >= self._next_emit_t:
            # do not "catch up" aggressively; drop frames if delayed
            self._next_emit_t = now + (1.0 / self.cfg.target_fps)
            return True

        return False
