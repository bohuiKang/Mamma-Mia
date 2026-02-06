from __future__ import annotations
from dataclasses import dataclass
from typing import List

import numpy as np
import supervision as sv

try:
    from edge.hw_ai.detect.types import Det
except Exception:  # fallback for FL/alt PYTHONPATH
    from hw_ai.detect.types import Det
from .types import Track, Tracks


@dataclass
class ByteTrackConfig:
    fps: float = 30.0
    track_activation_threshold: float = 0.25
    lost_track_buffer: int = 30
    minimum_matching_threshold: float = 0.8
    minimum_consecutive_frames: int = 1
    min_box_area: float = 10.0


class ByteTrackSV:
    """
    supervision.ByteTrack wrapper (v0.27.0 compatible)
    """

    def __init__(self, cfg: ByteTrackConfig):
        self.cfg = cfg
        self.tracker = sv.ByteTrack(
            track_activation_threshold=cfg.track_activation_threshold,
            lost_track_buffer=cfg.lost_track_buffer,
            minimum_matching_threshold=cfg.minimum_matching_threshold,
            frame_rate=int(round(cfg.fps)),
            minimum_consecutive_frames=cfg.minimum_consecutive_frames,
        )

    def update(self, dets: List[Det]) -> Tracks:
        if not dets:
            detections = sv.Detections(
                xyxy=np.zeros((0, 4), dtype=np.float32),
                confidence=np.zeros((0,), dtype=np.float32),
                class_id=np.zeros((0,), dtype=np.int32),
            )
        else:
            xyxy = np.array([[d.x1, d.y1, d.x2, d.y2] for d in dets], dtype=np.float32)
            conf = np.array([d.score for d in dets], dtype=np.float32)
            cls  = np.array([d.cls for d in dets], dtype=np.int32)

            detections = sv.Detections(
                xyxy=xyxy,
                confidence=conf,
                class_id=cls,
            )

        detections = self.tracker.update_with_detections(detections)

        tracks: Tracks = []
        if len(detections) == 0:
            return tracks

        for i in range(len(detections)):
            x1, y1, x2, y2 = detections.xyxy[i]
            area = max(0.0, (x2 - x1)) * max(0.0, (y2 - y1))
            if area < self.cfg.min_box_area:
                continue

            tracks.append(
                Track(
                    track_id=int(detections.tracker_id[i]),
                    x1=float(x1),
                    y1=float(y1),
                    x2=float(x2),
                    y2=float(y2),
                    score=float(detections.confidence[i]),
                    cls=int(detections.class_id[i]),
                )
            )

        return tracks
