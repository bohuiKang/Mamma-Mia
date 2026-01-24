from __future__ import annotations
from dataclasses import dataclass
import numpy as np

@dataclass
class FramePacket:
    # NOTE: this is wall-clock epoch time (ms), not source PTS
    ts_ms: int

    # sequential id in read order (NOT suitable for rebuild under fps scheduling)
    frame_id: int

    # source position from cv2.VideoCapture (best-effort)
    src_pos_msec: int       # CAP_PROP_POS_MSEC (0 if unknown)
    src_pos_frames: int     # CAP_PROP_POS_FRAMES (0 if unknown)

    frame_bgr: np.ndarray
