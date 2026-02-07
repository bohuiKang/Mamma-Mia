from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from hw_ai.track.types import Tracks
from .types import EventCandidate

from hw_ai.config.match_criteria import (
    MATCH_THRESHOLD,
    MATCH_MIN_DURATION_SEC,
    EVENT_COOLDOWN_SEC,
)


@dataclass
class EventConfig:
    """
    Backward compatible config.

    - match_scores를 update()에 넘기는 경우 (Story 1-2 모드):
        START: match_score >= threshold 가 match_hold_ms 연속 유지
        END: track 종료(lost gap) 시 강제 종료
        cooldown: END 후 cooldown_ms 동안 동일 track 재시작 방지
    - match_scores가 None인 경우:
        기존 min_hits 방식 유지 (legacy)
    """
    # legacy
    min_hits: int = 5

    # track termination detection (ms)
    max_gap_ms: int = 1200

    # new (Story 1-2)
    match_threshold: float = float(MATCH_THRESHOLD)
    match_hold_ms: int = int(MATCH_MIN_DURATION_SEC * 1000)   # 1.0s => 1000ms
    cooldown_ms: int = int(EVENT_COOLDOWN_SEC * 1000)         # 5.0s => 5000ms


@dataclass
class _TrackState:
    first_seen_ts_ms: int
    last_seen_ts_ms: int
    frames_seen: int
    started: bool

    # continuous match hold time
    match_hold_ms: int

    # last bbox
    x1: float
    y1: float
    x2: float
    y2: float
    score: float
    cls: int

    # event id
    event_id: str


class EventSelector:
    """
    Turn per-frame Tracks into START/END event candidates.

    - New mode (Story 1-2): update(..., match_scores=...) supplied
    - Legacy mode: match_scores=None
    """

    def __init__(self, cfg: EventConfig):
        self.cfg = cfg
        self.states: Dict[int, _TrackState] = {}
        self._seq = 0

        # track_id -> cooldown until ts_ms
        self._cooldown_until: Dict[int, int] = {}

    def _new_event_id(self, track_id: int) -> str:
        self._seq += 1
        return f"trk{track_id}-e{self._seq}"

    def update(
        self,
        ts_ms: int,
        tracks: Tracks,
        match_scores: Optional[Dict[int, float]] = None,
        event_id: Optional[int] = 0,
    ) -> List[EventCandidate]:
        out: List[EventCandidate] = []

        seen_ids = set()
        for t in tracks:
            if t.track_id < 0:
                continue
            tid = int(t.track_id)
            seen_ids.add(tid)

            st = self.states.get(tid)
            if st is None:
                st = _TrackState(
                    first_seen_ts_ms=ts_ms,
                    last_seen_ts_ms=ts_ms,
                    frames_seen=1,
                    started=False,
                    match_hold_ms=0,
                    x1=t.x1, y1=t.y1, x2=t.x2, y2=t.y2,
                    score=t.score,
                    cls=t.cls,
                    event_id=self._new_event_id(event_id),
                )
                self.states[tid] = st
            else:
                delta = max(0, ts_ms - st.last_seen_ts_ms)

                st.last_seen_ts_ms = ts_ms
                st.frames_seen += 1
                st.x1, st.y1, st.x2, st.y2 = t.x1, t.y1, t.x2, t.y2
                st.score = t.score
                st.cls = t.cls

                # Story 1-2 mode: continuous hold
                if match_scores is not None:
                    mscore = float(match_scores.get(tid, 0.0))
                    if mscore >= self.cfg.match_threshold:
                        st.match_hold_ms += delta
                    else:
                        st.match_hold_ms = 0

            # START 조건
            if not st.started:
                cd_until = int(self._cooldown_until.get(tid, 0))
                if ts_ms < cd_until:
                    continue

                if match_scores is None:
                    # legacy
                    if st.frames_seen >= self.cfg.min_hits:
                        st.started = True
                        out.append(self._emit("START", st, reason="min_hits_reached"))
                else:
                    # Story 1-2
                    if st.match_hold_ms >= self.cfg.match_hold_ms:
                        st.started = True
                        out.append(self._emit("START", st, reason="match_hold_reached"))

        # END 조건: track 종료(lost gap)
        to_delete: List[int] = []
        for tid, st in self.states.items():
            if tid in seen_ids:
                continue

            gap = ts_ms - st.last_seen_ts_ms
            if gap >= self.cfg.max_gap_ms:
                if st.started:
                    out.append(self._emit("END", st, reason="lost_gap"))
                    self._cooldown_until[tid] = int(ts_ms + self.cfg.cooldown_ms)
                to_delete.append(tid)

        for tid in to_delete:
            self.states.pop(tid, None)

        return out

    def flush(self, ts_ms: int) -> List[EventCandidate]:
        out: List[EventCandidate] = []
        for tid, st in list(self.states.items()):
            if st.started:
                out.append(self._emit("END", st, reason="flush"))
                self._cooldown_until[tid] = int(ts_ms + self.cfg.cooldown_ms)
        self.states.clear()
        return out

    def _emit(self, status: str, st: _TrackState, reason: str) -> EventCandidate:
        end_ts = st.last_seen_ts_ms
        duration = end_ts - st.first_seen_ts_ms
        return EventCandidate(
            status=status,  # type: ignore
            event_id=st.event_id,
            track_id=int(st.event_id.split("-")[0][3:]) if st.event_id.startswith("trk") else -1,
            start_ts_ms=st.first_seen_ts_ms,
            end_ts_ms=end_ts,
            x1=float(st.x1), y1=float(st.y1), x2=float(st.x2), y2=float(st.y2),
            score=float(st.score),
            cls=int(st.cls),
            reason=reason,
            frames_seen=int(st.frames_seen),
            last_seen_ts_ms=int(st.last_seen_ts_ms),
            duration_ms=int(duration),
        )
