import os
import sys
import time
import json
import glob
import signal
import sqlite3
import shutil
import subprocess
import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

# =============================
# DB 스키마
# =============================
def init_db(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
    CREATE TABLE IF NOT EXISTS segments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      cam_id TEXT NOT NULL,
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
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_segments_cam_time ON segments(cam_id, start_ts_ms, end_ts_ms);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_segments_time ON segments(start_ts_ms, end_ts_ms);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_segments_deleted ON segments(deleted_at_ms);")
    conn.commit()
    return conn