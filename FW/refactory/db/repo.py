from __future__ import annotations
import os
import sqlite3
from dataclasses import dataclass
from typing import List, Optional, Tuple

from utils.time import now_utc, iso_kst, epoch_ms

@dataclass(frozen=True)
class SegmentRow:
    segment_path: str
    start_ts_ms: int
    end_ts_ms: Optional[int]

class SegmentRepo:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def insert_open(
        self,
        *,
        cam_id: str,
        session: str,
        fragment_id: int,
        path: str,
        start_ts_ms: int,
        start_iso: str,
        mode: str,
        width: int,
        height: int,
        fps: int,
        bitrate_kbps: int,
        notes: str,
    ) -> None:
        self.conn.execute(
            """INSERT OR IGNORE INTO segments
               (cam_id, session, fragment_id, segment_path, start_ts_ms, start_iso,
                mode, width, height, fps, bitrate_kbps, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (cam_id, session, fragment_id, path, start_ts_ms, start_iso,
             mode, width, height, fps, bitrate_kbps, notes)
        )
        self.conn.commit()

    def update_close(self, path: str, *, end_ts_ms: int, end_iso: str, file_size_bytes: Optional[int], duration_ms: Optional[int]) -> None:
        self.conn.execute(
            """UPDATE segments
               SET end_ts_ms=?, end_iso=?, file_size_bytes=?, duration_ms=?
               WHERE segment_path=?""",
            (end_ts_ms, end_iso, file_size_bytes, duration_ms, path)
        )
        self.conn.commit()

    def mark_deleted(self, path: str, reason: str) -> None:
        self.conn.execute(
            """UPDATE segments
               SET deleted_at_ms=?, delete_reason=?
               WHERE segment_path=?""",
            (epoch_ms(now_utc()), reason, path)
        )
        self.conn.commit()

    def get_start_ts(self, path: str) -> Optional[int]:
        cur = self.conn.execute("SELECT start_ts_ms FROM segments WHERE segment_path=?", (path,))
        row = cur.fetchone()
        return int(row[0]) if row else None

    def list_undeleted_oldest(self) -> List[Tuple[str, int]]:
        cur = self.conn.execute(
            """SELECT segment_path, start_ts_ms
               FROM segments
               WHERE deleted_at_ms IS NULL
               ORDER BY start_ts_ms ASC"""
        )
        return [(r[0], int(r[1])) for r in cur.fetchall()]

    def oldest_deletable(self, limit: int = 50) -> List[str]:
        cur = self.conn.execute(
            """SELECT segment_path
               FROM segments
               WHERE end_ts_ms IS NOT NULL
                 AND deleted_at_ms IS NULL
               ORDER BY start_ts_ms ASC
               LIMIT ?""",
            (limit,)
        )
        return [r[0] for r in cur.fetchall()]

    def query_overlap(self, cam_id: str, *, start_ms: int, end_ms: int) -> List[SegmentRow]:
        rows = self.conn.execute(
            """SELECT segment_path, start_ts_ms, end_ts_ms
               FROM segments
               WHERE cam_id=?
                 AND deleted_at_ms IS NULL
                 AND start_ts_ms < ?
                 AND (end_ts_ms IS NULL OR end_ts_ms > ?)
               ORDER BY start_ts_ms ASC""",
            (cam_id, end_ms, start_ms)
        ).fetchall()
        out: List[SegmentRow] = []
        for seg_path, st, ed in rows:
            out.append(SegmentRow(seg_path, int(st), int(ed) if ed is not None else None))
        return out
