from __future__ import annotations
from dataclasses import dataclass
from typing import Literal, Optional

EventStatus = Literal["START", "END"]

@dataclass
class EventCandidate:
    status: EventStatus

    event_id: str          # stable id for this event instance
    track_id: int

    start_ts_ms: int
    end_ts_ms: int

    # last known bbox (xyxy)
    x1: float
    y1: float
    x2: float
    y2: float

    score: float
    cls: int

    reason: str            # why emitted (e.g. "min_hits_reached", "lost_gap")
    frames_seen: int
    last_seen_ts_ms: int

    duration_ms: int
