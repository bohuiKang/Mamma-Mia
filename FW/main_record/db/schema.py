from __future__ import annotations
import sqlite3

# SCHEMA table 내용은 README.md에 있음.
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS segments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cctv_id TEXT NOT NULL,
  session TEXT NOT NULL,

  fragment_id INTEGER,
  segment_path TEXT NOT NULL UNIQUE,

  start_ts_ms INTEGER NOT NULL,
  end_ts_ms   INTEGER,
  start_iso   TEXT NOT NULL,
  end_iso     TEXT,

  start_pts_ns INTEGER,
  end_pts_ns   INTEGER,
  duration_ms  INTEGER,

  file_size_bytes INTEGER,
  mode TEXT,
  width INTEGER,
  height INTEGER,
  fps INTEGER,
  bitrate_kbps INTEGER,

  deleted_at_ms INTEGER,
  delete_reason TEXT,

  notes TEXT
);
CREATE INDEX IF NOT EXISTS idx_segments_cam_time ON segments(cctv_id, start_ts_ms, end_ts_ms);
CREATE INDEX IF NOT EXISTS idx_segments_time ON segments(start_ts_ms, end_ts_ms);
CREATE INDEX IF NOT EXISTS idx_segments_deleted ON segments(deleted_at_ms);
"""

def init_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    # executescript can run multiple statements
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn
