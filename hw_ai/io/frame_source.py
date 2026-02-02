from __future__ import annotations
import time
import os
from dataclasses import dataclass
from typing import Iterator, Optional

import cv2

from .types import FramePacket
from .scheduler import FrameScheduler, ScheduleConfig

@dataclass
class SourceConfig:
    uri: str                       # rtsp://... or path/to.mp4 or "0"(webcam)
    reconnect: bool = True
    reconnect_backoff_sec: float = 1.0
    max_read_fail: int = 30        # consecutive fails to trigger reconnect
    buffersize: int = 1            # best-effort; may be ignored by backend

class FrameSource:
    def __init__(self, src_cfg: SourceConfig, sch_cfg: ScheduleConfig):
        self.src_cfg = src_cfg
        self.scheduler = FrameScheduler(sch_cfg)
        self.cap: Optional[cv2.VideoCapture] = None

    def _open(self) -> None:
        uri = self.src_cfg.uri
        if uri.isdigit():
            cap = cv2.VideoCapture(int(uri))
        else:
            cap = cv2.VideoCapture(uri)

        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, self.src_cfg.buffersize)
        except Exception:
            pass

        self.cap = cap

    def _close(self) -> None:
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
        self.cap = None

    def packets(self) -> Iterator[FramePacket]:
        if self.cap is None:
            self._open()

        assert self.cap is not None
        frame_id = 0
        fail = 0

        while True:
            ok, frame = self.cap.read()
            if not ok or frame is None:
                fail += 1
                # EOF handling for local files (smoke tests): stop iteration instead of busy-loop
                if (not self.src_cfg.reconnect) and os.path.exists(self.src_cfg.uri):
                    break
            
                if self.src_cfg.reconnect and fail >= self.src_cfg.max_read_fail:
                    self._close()
                    time.sleep(self.src_cfg.reconnect_backoff_sec)
                    self._open()
                    fail = 0
                else:
                    time.sleep(0.01)
                continue

            fail = 0

            # best-effort source position (works best for files; may be 0/unreliable for RTSP)
            try:
                src_pos_msec = int(self.cap.get(cv2.CAP_PROP_POS_MSEC) or 0)
            except Exception:
                src_pos_msec = 0
            try:
                src_pos_frames = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES) or 0)
            except Exception:
                src_pos_frames = 0

            if self.scheduler.should_emit(frame_id):
                ts_ms = int(time.time() * 1000)  # wall-clock epoch ms
                yield FramePacket(
                    ts_ms=ts_ms,
                    frame_id=frame_id,
                    src_pos_msec=src_pos_msec,
                    src_pos_frames=src_pos_frames,
                    frame_bgr=frame,
                )

            frame_id += 1
