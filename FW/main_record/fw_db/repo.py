from __future__ import annotations
import sqlite3
from dataclasses import dataclass
from typing import List, Optional, Tuple

from fw_utils.fw_time import now_utc, epoch_ms
from fw_utils.fw_log import get_logger

# 레코드 객체로 돌려주기 위한 타입 정의, 불변, 읽기 전용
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
    
    # 세그먼트 저장시에 채울수 있는 값 채우기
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

    # 삭제시에 db에서 삭제 기록
    def mark_deleted(self, path: str, reason: str) -> None:
        # execute로 Cursor 반환 -> rowcount 있음
        cur = self.conn.execute(
            """UPDATE segments
               SET deleted_at_ms=?, delete_reason=?
               WHERE source_path=?""",
            (epoch_ms(now_utc()), reason, path)
        )
        self.conn.commit()
        if cur.rowcount == 0:
            self.log.warning("DB mark_deleted matched 0 rows: %s", path)

    # duration 계산을 위해 segment_start_ts_ms 꺼내오는 헬퍼
    def get_start_ts(self, path: str) -> Optional[int]:
        cur = self.conn.execute("SELECT segment_start_ts_ms FROM segments WHERE source_path=?", (path,))
        row = cur.fetchone()
        return int(row[0]) if row else None

    # 삭제되지 않은 세그먼트를 오래된 순으로 전체 나열
    def list_undeleted_oldest(self) -> List[Tuple[str, int]]:
        cur = self.conn.execute(
            """SELECT source_path, segment_start_ts_ms
               FROM segments
               WHERE deleted_at_ms IS NULL
               ORDER BY segment_start_ts_ms ASC"""
        )
        return [(r[0], int(r[1])) for r in cur.fetchall()]

    # 삭제 가능한 세그먼트 중 오래된 것부터 N개만 뽑기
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

    # 시간 범위와 겹치는 세그먼트 조회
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

    # 가장 최신 닫힌 세그먼트 1개 뽑는 함수 - 실시간 화면 분석 대비 
    def latest_closed(self, cctv_id: str) -> Optional[str]:
        cur = self.conn.execute(
            """SELECT source_path
            FROM segments
            WHERE cctv_id=?
                AND deleted_at_ms IS NULL
                AND segment_end_ts_ms IS NOT NULL
            ORDER BY segment_end_ts_ms DESC
            LIMIT 1""",
            (cctv_id,)
        )
        row = cur.fetchone()
        return row[0] if row else None
