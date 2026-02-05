from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple
from pathlib import Path

from fw_config import Config
from fw_db.schema import init_db, open_db
from fw_db.repo import SegmentRepo
from maintenance.cleanup import enforce_retention, enforce_disk_safety
from fw_utils.fw_time import now_kst, now_utc, iso_kst, epoch_ms
from fw_utils.fw_log import get_logger
from search.service import ensure_ffmpeg

@dataclass
class _FileState:
    last_size: int
    stable_count: int

class Recorder:
    """Windows-friendly recorder.

    - Uses FFmpeg + DirectShow (dshow) to record and segment MP4 files.
    - Tracks segment lifecycle by polling the session directory:
        * when a new .mp4 appears -> insert_open
        * when its size becomes stable (and a newer file exists) -> update_close
    This keeps your SQLite schema/repo unchanged, while avoiding GStreamer/PyGObject on Windows.
    """

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.log = get_logger("cctv.recorder")

        os.makedirs(cfg.root_dir, exist_ok=True)
        self.session_name = now_kst().strftime("%Y%m%d_%H%M%S")
        self.session_dir = os.path.join(cfg.root_dir, self.session_name)
        os.makedirs(self.session_dir, exist_ok=True)

        self.db_path = str((Path(__file__).resolve().parents[2] / "instance" / "metadata.sqlite3"))
        if not os.path.exists(self.db_path):
            conn = init_db(self.db_path)
            conn.close()

        conn = open_db(self.db_path)
        self.repo = SegmentRepo(conn)

        self._proc: Optional[subprocess.Popen] = None
        self._stopping = False

        # tracking
        self._known: Dict[str, _FileState] = {}
        self._opened: Dict[str, Tuple[int, str]] = {}  # path -> (start_ts_ms, start_iso)
        self._closed: Dict[str, bool] = {}

        self._last_retention = 0.0
        self._last_disk = 0.0

    def _ffmpeg_cmd(self) -> list[str]:
        ensure_ffmpeg()

        # Output pattern: seg_YYYYmmddTHHMMSS+0900_00001.mp4
        # We'll keep the timestamp in filename for debugging; numbering comes from segment muxer.
        out_pattern = os.path.join(self.session_dir, "seg_%Y%m%dT%H%M%S.mp4")

        # Device:
        #   - If cfg.device == "default": try default video device (often works)
        #   - Else: use exact DirectShow device name (quotes are important)
        if self.cfg.device == "default":
            dshow_in = "video=default"
        else:
            dshow_in = f'video={self.cfg.device}'

        # Notes on flags:
        # -rtbufsize: reduce buffer overrun for webcams
        # -fflags nobuffer + low_delay: reduce latency (optional)
        # segment muxer creates multiple files.
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel", "warning",
            "-f", "dshow",
            "-rtbufsize", "256M",
            "-i", dshow_in,
            "-vf", f"scale={self.cfg.width}:{self.cfg.height},fps={self.cfg.source_native_fps}",
            "-an",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-tune", "zerolatency",
            "-b:v", f"{self.cfg.bitrate_kbps}k",
            "-pix_fmt", "yuv420p",
            "-f", "segment",
            "-segment_time", str(self.cfg.segment_seconds),
            "-reset_timestamps", "1",
            "-strftime", "1",
            "-segment_format_options", "movflags=+faststart",
            out_pattern,
        ]
        return cmd

    def _scan_segments(self) -> None:
        # List mp4 files (sorted by name; with -strftime they are timestamped, so lexical sort works)
        files = []
        try:
            for name in os.listdir(self.session_dir):
                if name.lower().endswith(".mp4"):
                    files.append(os.path.join(self.session_dir, name))
        except FileNotFoundError:
            return

        files.sort()
        if not files:
            return

        # detect newly appeared files -> insert_open
        for p in files:
            if p in self._opened:
                continue
            # infer "start" at first sight (best-effort)
            st_utc = now_utc()
            self._opened[p] = (epoch_ms(st_utc), iso_kst(st_utc))
            self.repo.insert_open(
                cctv_id=self.cfg.cctv_id,
                session=self.session_name,
                fragment_id=self._infer_fragment_id(p),
                path=p,
                segment_start_ts_ms=self._opened[p][0],
                start_iso=self._opened[p][1],
                mode=self.cfg.mode,
                width=self.cfg.width,
                height=self.cfg.height,
                source_native_fps=self.cfg.source_native_fps,
                bitrate_kbps=self.cfg.bitrate_kbps,
                notes=json.dumps({"backend": "ffmpeg", "cmd": self._ffmpeg_cmd()}, ensure_ascii=False),
            )
            self.log.info("Segment opened: %s", p)

        # update stability info
        for p in files:
            try:
                sz = os.path.getsize(p)
            except FileNotFoundError:
                continue
            st = self._known.get(p)
            if st is None:
                self._known[p] = _FileState(last_size=sz, stable_count=0)
            else:
                if sz == st.last_size:
                    st.stable_count += 1
                else:
                    st.last_size = sz
                    st.stable_count = 0

        # Close policy:
        # - Never close the last file (likely being written)
        # - Close a file if:
        #     a) it's not the last file
        #     b) its size has been stable for stable_scans
        for p in files[:-1]:
            if self._closed.get(p):
                continue
            st = self._known.get(p)
            if not st:
                continue
            if st.stable_count >= self.cfg.stable_scans:
                self._db_update_close(p)
                self._closed[p] = True
                self.log.info("Segment closed: %s", p)

    def _infer_fragment_id(self, path: str) -> int:
        # extract _00012 from filename if present
        base = os.path.basename(path)
        m = None
        try:
            m = __import__("re").search(r"_(\d{5})\.mp4$", base)
        except Exception:
            m = None
        return int(m.group(1)) if m else -1

    def _db_update_close(self, path: str) -> None:
        end_utc = now_utc()
        segment_end_ts_ms = epoch_ms(end_utc)
        end_iso = iso_kst(end_utc)

        size = None
        for _ in range(6):
            try:
                size = os.path.getsize(path)
                break
            except FileNotFoundError:
                time.sleep(0.2)

        start_ts = self.repo.get_start_ts(path)
        duration_ms = max(0, segment_end_ts_ms - start_ts) if start_ts is not None else None

        self.repo.update_close(
            path,
            segment_end_ts_ms=segment_end_ts_ms,
            end_iso=end_iso,
            file_size_bytes=size,
            duration_ms=duration_ms,
        )

    def start(self) -> None:
        cmd = self._ffmpeg_cmd()
        self.log.info("Session dir: %s", self.session_dir)
        self.log.info("DB: %s", self.db_path)
        self.log.info("FFmpeg cmd: %s", " ".join(cmd))

        def _sig_handler(signum, frame):
            self.log.info("Signal %s received; stopping", signum)
            self.stop()

        signal.signal(signal.SIGINT, _sig_handler)
        try:
            signal.signal(signal.SIGTERM, _sig_handler)
        except Exception:
            # Windows may not support SIGTERM reliably in console
            pass

        self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, text=True)
        self.log.info("Recording started (ffmpeg pid=%s)", self._proc.pid)

        try:
            while not self._stopping:
                now = time.time()

                # periodic maintenance
                if now - self._last_retention >= self.cfg.retention_check_interval_sec:
                    enforce_retention(self.cfg, self.repo)
                    self._last_retention = now
                if now - self._last_disk >= self.cfg.disk_check_interval_sec:
                    enforce_disk_safety(self.cfg, self.repo)
                    self._last_disk = now

                self._scan_segments()

                # if ffmpeg exited unexpectedly, stop
                if self._proc and self._proc.poll() is not None:
                    self.log.error("ffmpeg exited with code=%s", self._proc.returncode)
                    break

                time.sleep(self.cfg.scan_interval_sec)
        finally:
            self.finalize()

    def stop(self) -> None:
        if self._stopping:
            return
        self._stopping = True
        try:
            if self._proc and self._proc.stdin:
                # send 'q' to stop ffmpeg gracefully
                self._proc.stdin.write("q\n")
                self._proc.stdin.flush()
        except Exception:
            pass
        try:
            if self._proc:
                self._proc.terminate()
        except Exception:
            pass

    def finalize(self) -> None:
        try:
            # one last scan to close previous segments
            self._scan_segments()
        except Exception:
            pass
        try:
            if self._proc:
                self._proc.wait(timeout=5)
        except Exception:
            pass
        try:
            self.repo.conn.close()
        except Exception:
            pass
        self.log.info("Stopped")
