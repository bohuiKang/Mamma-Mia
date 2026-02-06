from __future__ import annotations
import sqlite3

# SCHEMA table 내용은 README.md에 있음.
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS segments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cctv_id TEXT NOT NULL,
  session TEXT NOT NULL,

  fragment_id INTEGER,
  source_path TEXT NOT NULL UNIQUE,

  segment_start_ts_ms INTEGER NOT NULL,
  segment_end_ts_ms   INTEGER,
  start_iso   TEXT NOT NULL,
  end_iso     TEXT,

  start_pts_ns INTEGER,
  end_pts_ns   INTEGER,
  duration_ms  INTEGER,

  file_size_bytes INTEGER,
  mode TEXT,
  width INTEGER,
  height INTEGER,
  source_native_fps INTEGER,
  bitrate_kbps INTEGER,

  deleted_at_ms INTEGER,
  delete_reason TEXT,

  notes TEXT
);
CREATE INDEX IF NOT EXISTS idx_segments_cam_time ON segments(cctv_id, segment_start_ts_ms, segment_end_ts_ms);
CREATE INDEX IF NOT EXISTS idx_segments_time ON segments(segment_start_ts_ms, segment_end_ts_ms);
CREATE INDEX IF NOT EXISTS idx_segments_deleted ON segments(deleted_at_ms);
"""

def init_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    # executescript can run multiple statements
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def open_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn
