from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from story2_3_track.src.track.types import Track, Tracks
from .types import EventCandidate


@dataclass
class EventConfig:
    min_hits: int = 5
    max_gap_ms: int = 1200
    min_duration_ms: int = 0   # 0이면 필터링 안 함


@dataclass
class _TrackState:
    # counting / timing
    first_seen_ts_ms: int
    last_seen_ts_ms: int
    frames_seen: int
    started: bool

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
    """

    def __init__(self, cfg: EventConfig):
        self.cfg = cfg
        self.states: Dict[int, _TrackState] = {}
        self._seq = 0

    def _new_event_id(self, track_id: int) -> str:
        self._seq += 1
        return f"trk{track_id}-e{self._seq}"

    def update(self, ts_ms: int, tracks: Tracks) -> List[EventCandidate]:
        out: List[EventCandidate] = []

        seen_ids = set()
        for t in tracks:
            if t.track_id < 0:
                continue
            seen_ids.add(t.track_id)

            st = self.states.get(t.track_id)
            if st is None:
                st = _TrackState(
                    first_seen_ts_ms=ts_ms,
                    last_seen_ts_ms=ts_ms,
                    frames_seen=1,
                    started=False,
                    x1=t.x1, y1=t.y1, x2=t.x2, y2=t.y2,
                    score=t.score,
                    cls=t.cls,
                    event_id=self._new_event_id(t.track_id),
                )
                self.states[t.track_id] = st
            else:
                st.last_seen_ts_ms = ts_ms
                st.frames_seen += 1
                st.x1, st.y1, st.x2, st.y2 = t.x1, t.y1, t.x2, t.y2
                st.score = t.score
                st.cls = t.cls

            # START 조건: 아직 start 안했고, min_hits 도달
            if (not st.started) and (st.frames_seen >= self.cfg.min_hits):
                st.started = True
                out.append(self._emit("START", st, reason="min_hits_reached"))

        # END 조건: 오래 안 보인 track 처리
        to_delete: List[int] = []
        for track_id, st in self.states.items():
            if track_id in seen_ids:
                continue

            gap = ts_ms - st.last_seen_ts_ms
            if gap >= self.cfg.max_gap_ms:
                # started가 된 경우에만 종료 이벤트를 낸다 (노이즈 방지)
                if st.started:
                    duration = st.last_seen_ts_ms - st.first_seen_ts_ms
                    if duration >= self.cfg.min_duration_ms:
                        out.append(self._emit("END", st, reason="lost_gap"))
                to_delete.append(track_id)

        for tid in to_delete:
            self.states.pop(tid, None)

        return out

    def flush(self, ts_ms: int) -> List[EventCandidate]:
        """
        Force-end all started tracks (e.g. shutdown).
        """
        out: List[EventCandidate] = []
        for _, st in list(self.states.items()):
            if st.started:
                duration = st.last_seen_ts_ms - st.first_seen_ts_ms
                if duration >= self.cfg.min_duration_ms:
                    out.append(self._emit("END", st, reason="flush"))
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
