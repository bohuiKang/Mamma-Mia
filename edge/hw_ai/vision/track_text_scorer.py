from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple
import time

from edge.hw_ai.config.match_criteria import (
    MATCH_TOPK,
    MATCH_THRESHOLD,
)


@dataclass
class TrackScoreState:
    frame_scores: List[float] = field(default_factory=list)
    match_score: float = 0.0
    last_seen_ts: float = 0.0
    last_raw: float = 0.0


class TrackTextScorer:
    """
    Track 단위 점수 누적/집계기.
    match_score(track) = mean(top-k(frame_scores))
    """

    def __init__(self, max_frames: int = 120, gc_seconds: float = 2.0) -> None:
        self.top_k = int(MATCH_TOPK)
        self.threshold = float(MATCH_THRESHOLD)
        self.max_frames = int(max_frames)
        self.gc_seconds = float(gc_seconds)
        self._state: Dict[int, TrackScoreState] = {}

    def gc(self, now_ts: Optional[float] = None) -> None:
        now = time.time() if now_ts is None else float(now_ts)
        dead = [tid for tid, st in self._state.items() if (now - st.last_seen_ts) > self.gc_seconds]
        for tid in dead:
            del self._state[tid]

    def _recompute_match_score(self, st: TrackScoreState) -> float:
        scores = st.frame_scores
        if not scores:
            return 0.0
        k = min(self.top_k, len(scores))
        topk = sorted(scores, reverse=True)[:k]
        return float(sum(topk) / len(topk))

    def update(self, track_id: int, raw_score: float, now_ts: Optional[float] = None) -> TrackScoreState:
        now = time.time() if now_ts is None else float(now_ts)
        st = self._state.get(track_id)
        if st is None:
            st = TrackScoreState()
            self._state[track_id] = st

        st.last_seen_ts = now
        st.last_raw = float(raw_score)

        st.frame_scores.append(float(raw_score))
        if len(st.frame_scores) > self.max_frames:
            st.frame_scores = st.frame_scores[-self.max_frames :]

        st.match_score = self._recompute_match_score(st)
        return st

    def get_state(self, track_id: int) -> Optional[TrackScoreState]:
        return self._state.get(track_id)

    def get_snapshot(self, track_id: int) -> dict:
        st = self._state.get(track_id)
        if st is None:
            return {"raw": 0.0, "match_score": 0.0}
        return {"raw": float(st.last_raw), "match_score": float(st.match_score)}
