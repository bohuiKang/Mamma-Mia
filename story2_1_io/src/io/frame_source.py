from __future__ import annotations
import time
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
        # webcam shortcut: "0" -> int(0)
        if uri.isdigit():
            cap = cv2.VideoCapture(int(uri))
        else:
            cap = cv2.VideoCapture(uri)

        # best-effort low-latency options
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
                if self.src_cfg.reconnect and fail >= self.src_cfg.max_read_fail:
                    self._close()
                    time.sleep(self.src_cfg.reconnect_backoff_sec)
                    self._open()
                    fail = 0
                else:
                    time.sleep(0.01)
                continue

            fail = 0
            if self.scheduler.should_emit(frame_id):
                ts_ms = int(time.time() * 1000)
                yield FramePacket(ts_ms=ts_ms, frame_id=frame_id, frame_bgr=frame)

            frame_id += 1
