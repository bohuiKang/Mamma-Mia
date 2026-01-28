from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple
import time

# ✅ Commit 1 기준값 import
from config.match_criteria import (
    MATCH_TOPK,
    MATCH_THRESHOLD,
)


@dataclass
class TrackScoreState:
    """
    Track-level scoring state (Story 1-2 기준).

    - frame_scores: 해당 track에서 관측된 프레임별 raw score 누적
    - match_score: mean(top-k(frame_scores))
    - last_seen_ts: 마지막으로 이 track을 업데이트한 시각
    - last_raw: 마지막 raw score
    """
    frame_scores: List[float] = field(default_factory=list)
    match_score: float = 0.0
    last_seen_ts: float = 0.0
    last_raw: float = 0.0


class TrackTextScorer:
    """
    Track 단위 CLIP 점수 계산기.

    Story 1-2 문서 기준:
    - match_score(track) = mean(top-k(frame_scores))
    """

    def __init__(
        self,
        max_frames: int = 120,
        gc_seconds: float = 2.0,
    ) -> None:
        self.top_k = int(MATCH_TOPK)
        self.threshold = float(MATCH_THRESHOLD)

        # 프레임 score 버퍼 크기 제한 (메모리 보호)
        self.max_frames = int(max_frames)

        # 오래된 track state GC
        self.gc_seconds = float(gc_seconds)

        self._state: Dict[int, TrackScoreState] = {}

    def gc(self, now_ts: Optional[float] = None) -> None:
        now = time.time() if now_ts is None else float(now_ts)
        dead = [
            tid
            for tid, st in self._state.items()
            if (now - st.last_seen_ts) > self.gc_seconds
        ]
        for tid in dead:
            del self._state[tid]

    def _recompute_match_score(self, st: TrackScoreState) -> float:
        scores = st.frame_scores
        if not scores:
            return 0.0
        k = min(self.top_k, len(scores))
        topk = sorted(scores, reverse=True)[:k]
        return float(sum(topk) / len(topk))

    def update(
        self,
        track_id: int,
        raw_score: float,
        now_ts: Optional[float] = None,
    ) -> TrackScoreState:
        now = time.time() if now_ts is None else float(now_ts)

        st = self._state.get(track_id)
        if st is None:
            st = TrackScoreState()
            self._state[track_id] = st

        st.last_seen_ts = now
        st.last_raw = float(raw_score)

        # 프레임 score 누적
        st.frame_scores.append(float(raw_score))
        if len(st.frame_scores) > self.max_frames:
            st.frame_scores = st.frame_scores[-self.max_frames :]

        # match_score 갱신
        st.match_score = self._recompute_match_score(st)
        return st

    def is_match(self, track_id: int) -> bool:
        st = self._state.get(track_id)
        if st is None:
            return False
        return st.match_score >= self.threshold

    def rank(self, track_ids: Iterable[int]) -> List[Tuple[int, float]]:
        pairs: List[Tuple[int, float]] = []
        for tid in track_ids:
            st = self._state.get(tid)
            if st is None:
                continue
            pairs.append((tid, st.match_score))
        pairs.sort(key=lambda x: x[1], reverse=True)
        return pairs

    def select_topk_matches(self, track_ids: Iterable[int]) -> List[int]:
        """
        match_score >= threshold 인 track 중
        match_score 내림차순으로 최대 MATCH_TOPK개 반환
        """
        ranked = self.rank(track_ids)
        out: List[int] = []
        for tid, _ in ranked:
            if self.is_match(tid):
                out.append(tid)
            if len(out) >= self.top_k:
                break
        return out

    def get_state(self, track_id: int) -> Optional[TrackScoreState]:
        return self._state.get(track_id)

    def get_snapshot(self, track_id: int) -> dict:
        st = self._state.get(track_id)
        if st is None:
            return {"raw": 0.0, "match_score": 0.0, "n_frames": 0}

        return {
            "raw": float(st.last_raw),
            "match_score": float(st.match_score),
            "n_frames": int(len(st.frame_scores)),
        }