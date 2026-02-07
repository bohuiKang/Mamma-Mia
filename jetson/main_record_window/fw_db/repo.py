from __future__ import annotations
import sqlite3
from dataclasses import dataclass
from typing import List, Optional, Tuple

from fw_utils.fw_time import now_utc, epoch_ms
from fw_utils.fw_log import get_logger

@dataclass(frozen=True)
class SegmentRow:
    source_path: str
    segment_start_ts_ms: int
    segment_end_ts_ms: Optional[int]

class SegmentRepo:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.log = get_logger("cctv.db")

    def insert_open(
        self,
        *,
        cctv_id: str,
        session: str,
        fragment_id: int,
        path: str,
        segment_start_ts_ms: int,
        start_iso: str,
        mode: str,
        width: int,
        height: int,
        source_native_fps: int,
        bitrate_kbps: int,
        notes: str,
    ) -> None:
        cur = self.conn.execute(
            """INSERT OR IGNORE INTO segments
               (cctv_id, session, fragment_id, source_path, segment_start_ts_ms, start_iso,
                mode, width, height, source_native_fps, bitrate_kbps, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (cctv_id, session, fragment_id, path, segment_start_ts_ms, start_iso,
             mode, width, height, source_native_fps, bitrate_kbps, notes)
        )
        self.conn.commit()
        if cur.rowcount == 0:
            self.log.warning("DB insert ignored (duplicate source_path): %s", path)

    def update_close(self, path: str, *, segment_end_ts_ms: int, end_iso: str, file_size_bytes: Optional[int], duration_ms: Optional[int]) -> None:
        cur = self.conn.execute(
            """UPDATE segments
               SET segment_end_ts_ms=?, end_iso=?, file_size_bytes=?, duration_ms=?
               WHERE source_path=?""",
            (segment_end_ts_ms, end_iso, file_size_bytes, duration_ms, path)
        )
        self.conn.commit()
        if cur.rowcount == 0:
            self.log.warning("DB update_close matched 0 rows: %s", path)

    def mark_deleted(self, path: str, reason: str) -> None:
        cur = self.conn.execute(
            """UPDATE segments
               SET deleted_at_ms=?, delete_reason=?
               WHERE source_path=?""",
            (epoch_ms(now_utc()), reason, path)
        )
        self.conn.commit()
        if cur.rowcount == 0:
            self.log.warning("DB mark_deleted matched 0 rows: %s", path)

    def get_start_ts(self, path: str) -> Optional[int]:
        cur = self.conn.execute("SELECT segment_start_ts_ms FROM segments WHERE source_path=?", (path,))
        row = cur.fetchone()
        return int(row[0]) if row else None

    def oldest_deletable(self, limit: int = 50) -> List[str]:
        cur = self.conn.execute(
            """SELECT source_path
               FROM segments
               WHERE segment_end_ts_ms IS NOT NULL
                 AND deleted_at_ms IS NULL
               ORDER BY segment_start_ts_ms ASC
               LIMIT ?""",
            (limit,)
        )
        return [r[0] for r in cur.fetchall()]

    def query_overlap(self, cctv_id: str, *, start_ms: int, end_ms: int) -> List[SegmentRow]:
        rows = self.conn.execute(
            """SELECT source_path, segment_start_ts_ms, segment_end_ts_ms
               FROM segments
               WHERE cctv_id=?
                 AND deleted_at_ms IS NULL
                 AND segment_end_ts_ms IS NOT NULL
                 AND segment_start_ts_ms < ?
                 AND segment_end_ts_ms > ?
               ORDER BY segment_start_ts_ms ASC""",
            (cctv_id, end_ms, start_ms)
        ).fetchall()
        out: List[SegmentRow] = []
        for seg_path, st, ed in rows:
            out.append(SegmentRow(seg_path, int(st), int(ed)))
        return out
