from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple
import time


@dataclass
class TrackScoreState:
    ema: float = 0.0
    hit_streak: int = 0
    last_seen_ts: float = 0.0
    last_raw: float = 0.0


class TrackTextScorer:
    """
    Track 단위 CLIP 점수를 EMA + hit-streak로 안정화하고
    텍스트 조건 만족 track만 top-k로 고른다.
    """

    def __init__(
        self,
        alpha: float = 0.6,
        thr_raw: float = 0.20,
        thr_ema: float = 0.22,
        hit_N: int = 2,
        top_k: int = 3,
        gc_seconds: float = 2.0,
    ) -> None:
        self.alpha = float(alpha)
        self.thr_raw = float(thr_raw)
        self.thr_ema = float(thr_ema)
        self.hit_N = int(hit_N)
        self.top_k = int(top_k)
        self.gc_seconds = float(gc_seconds)
        self._state: Dict[int, TrackScoreState] = {}

    def gc(self, now_ts: Optional[float] = None) -> None:
        now = time.time() if now_ts is None else float(now_ts)
        dead = [tid for tid, st in self._state.items() if (now - st.last_seen_ts) > self.gc_seconds]
        for tid in dead:
            del self._state[tid]

    def update(self, track_id: int, raw_score: float, now_ts: Optional[float] = None) -> TrackScoreState:
        now = time.time() if now_ts is None else float(now_ts)
        st = self._state.get(track_id)
        if st is None:
            st = TrackScoreState(
                ema=float(raw_score),
                hit_streak=0,
                last_seen_ts=now,
                last_raw=float(raw_score),
            )
            self._state[track_id] = st

        st.last_seen_ts = now
        st.last_raw = float(raw_score)

        st.ema = (self.alpha * float(raw_score)) + ((1.0 - self.alpha) * st.ema)

        if float(raw_score) >= self.thr_raw:
            st.hit_streak += 1
        else:
            st.hit_streak = 0

        return st

    def is_match(self, track_id: int) -> bool:
        st = self._state.get(track_id)
        if st is None:
            return False
        return (st.ema >= self.thr_ema) and (st.hit_streak >= self.hit_N)

    def rank(self, track_ids: Iterable[int]) -> List[Tuple[int, float]]:
        pairs: List[Tuple[int, float]] = []
        for tid in track_ids:
            st = self._state.get(tid)
            if st is None:
                continue
            pairs.append((tid, st.ema))
        pairs.sort(key=lambda x: x[1], reverse=True)
        return pairs

    def select_topk_matches(self, track_ids: Iterable[int]) -> List[int]:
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
        """Return latest scoring state for track_id."""
        st = getattr(self, "states", {}).get(track_id) if hasattr(self, "states") else None
        if st is None:
            return {"raw": 0.0, "ema": 0.0, "hit": 0}
        # 다양한 필드명 방어
        raw = float(getattr(st, "last_raw", getattr(st, "raw", 0.0)) or 0.0)
        ema = float(getattr(st, "ema", 0.0) or 0.0)
        hit = int(getattr(st, "hit", getattr(st, "hit_streak", 0)) or 0)
        return {"raw": raw, "ema": ema, "hit": hit}

