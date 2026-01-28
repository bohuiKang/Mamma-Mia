from __future__ import annotations
import json
import os
import signal
import time
from typing import Dict, Tuple, Optional

import gi
gi.require_version("Gst", "1.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gst, GLib

from config import Config
from db.schema import init_db
from db.repo import SegmentRepo
from gst.pipelines import detect_mode_v4l2, build_record_pipeline
from maintenance.cleanup import enforce_retention, enforce_disk_safety
from utils.time import now_kst, now_utc, iso_kst, epoch_ms
from utils.log import get_logger

class Recorder:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.log = get_logger("cctv.recorder")

        os.makedirs(cfg.root_dir, exist_ok=True)
        self.session_name = now_kst().strftime("%Y%m%d_%H%M%S")
        self.session_dir = os.path.join(cfg.root_dir, self.session_name)
        os.makedirs(self.session_dir, exist_ok=True)

        self.db_path = os.path.join(cfg.root_dir, "metadata.sqlite3")
        conn = init_db(self.db_path)
        self.repo = SegmentRepo(conn)

        mode = cfg.mode.lower()
        if mode == "auto":
            mode = detect_mode_v4l2(cfg.device)
        self.mode = mode

        self.pipeline_str = build_record_pipeline(cfg, session_dir=self.session_dir, mode=self.mode)

        self.pipeline: Optional[Gst.Pipeline] = None
        self.loop: Optional[GLib.MainLoop] = None
        self._stopping = False

        self.fragment_path: Dict[int, str] = {}
        self.seg_start: Dict[str, Tuple[int, str]] = {}

    # ---------- splitmuxsink location callback ----------
    def _make_segment_path(self, fragment_id: int) -> str:
        ts = now_kst().strftime("%Y%m%dT%H%M%S%z")
        filename = f"seg_{ts}_{fragment_id:05d}.mp4"
        return os.path.join(self.session_dir, filename)

    def on_format_location(self, splitmux, fragment_id):
        fid = int(fragment_id)
        path = self._make_segment_path(fid)
        self.fragment_path[fid] = path
        st_utc = now_utc()
        self.seg_start[path] = (epoch_ms(st_utc), iso_kst(st_utc))
        return path

    def on_format_location_full(self, splitmux, fragment_id, first_sample):
        return self.on_format_location(splitmux, fragment_id)

    # ---------- DB helpers ----------
    def _db_insert_open(self, fragment_id: int, path: str) -> None:
        start_ts_ms, start_iso = self.seg_start.get(path, (epoch_ms(now_utc()), iso_kst(now_utc())))
        notes = json.dumps({"pipeline": self.pipeline_str}, ensure_ascii=False)

        self.repo.insert_open(
            cam_id=self.cfg.cam_id,
            session=self.session_name,
            fragment_id=fragment_id,
            path=path,
            start_ts_ms=start_ts_ms,
            start_iso=start_iso,
            mode=self.mode,
            width=self.cfg.width,
            height=self.cfg.height,
            fps=self.cfg.fps,
            bitrate_kbps=self.cfg.bitrate_kbps,
            notes=notes,
        )

    def _db_update_close(self, path: str) -> None:
        end_utc = now_utc()
        end_ts_ms = epoch_ms(end_utc)
        end_iso = iso_kst(end_utc)

        size = None
        for _ in range(6):
            try:
                size = os.path.getsize(path)
                break
            except FileNotFoundError:
                time.sleep(0.2)

        start_ts = self.repo.get_start_ts(path)
        duration_ms = max(0, end_ts_ms - start_ts) if start_ts is not None else None

        self.repo.update_close(
            path,
            end_ts_ms=end_ts_ms,
            end_iso=end_iso,
            file_size_bytes=size,
            duration_ms=duration_ms,
        )

    # ---------- bus messages ----------
    @staticmethod
    def _get_location_from_structure(s) -> Optional[str]:
        for key in ("location", "filename", "path"):
            try:
                if s.has_field(key):
                    v = s.get_value(key)
                    if isinstance(v, str) and v:
                        return v
            except Exception:
                continue
        return None

    def on_bus_message(self, bus, message):
        t = message.type

        if t == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            self.log.error("GST ERROR: %s | debug=%s", err, debug)
            self.stop()
            return

        if t == Gst.MessageType.EOS:
            self.log.info("GST EOS received")
            self.stop()
            return

        if t == Gst.MessageType.ELEMENT:
            s = message.get_structure()
            if not s:
                return
            name = s.get_name().lower()

            if "fragment-opened" in name:
                loc = self._get_location_from_structure(s)
                if loc:
                    fid = None
                    for k, v in self.fragment_path.items():
                        if v == loc:
                            fid = k
                            break
                    self._db_insert_open(fid if fid is not None else -1, loc)
                    self.log.info("Segment opened: %s", loc)
                return

            if "fragment-closed" in name:
                loc = self._get_location_from_structure(s)
                if loc:
                    self._db_update_close(loc)
                    self.log.info("Segment closed: %s", loc)
                return

    # ---------- lifecycle ----------
    def start(self) -> None:
        Gst.init(None)
        self.loop = GLib.MainLoop()

        self.log.info("Session dir: %s", self.session_dir)
        self.log.info("DB: %s", self.db_path)
        self.log.info("Mode: %s", self.mode)
        self.log.info("Pipeline: %s", self.pipeline_str)

        self.pipeline = Gst.parse_launch(self.pipeline_str)

        smux = self.pipeline.get_by_name("smux")
        if smux:
            connected = False
            try:
                smux.connect("format-location-full", self.on_format_location_full)
                connected = True
            except Exception:
                pass
            if not connected:
                try:
                    smux.connect("format-location", self.on_format_location)
                    connected = True
                except Exception:
                    pass
            if connected:
                self.log.info("splitmuxsink location callback connected")
            else:
                self.log.warning("splitmuxsink callback NOT connected; will use default location pattern")

        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self.on_bus_message)

        # periodic maintenance
        GLib.timeout_add_seconds(self.cfg.retention_check_interval_sec, lambda: enforce_retention(self.cfg, self.repo))
        GLib.timeout_add_seconds(self.cfg.disk_check_interval_sec, lambda: enforce_disk_safety(self.cfg, self.repo))

        enforce_retention(self.cfg, self.repo)
        enforce_disk_safety(self.cfg, self.repo)

        ret = self.pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            self.log.error("Failed to set pipeline to PLAYING")
            self.stop()
            return

        def _sig_handler(signum, frame):
            self.log.info("Signal %s received; stopping", signum)
            self.stop()

        signal.signal(signal.SIGINT, _sig_handler)
        signal.signal(signal.SIGTERM, _sig_handler)

        self.log.info("Recording started")
        try:
            self.loop.run()
        finally:
            self.finalize()

    def stop(self) -> None:
        if self._stopping:
            return
        self._stopping = True
        try:
            if self.pipeline:
                self.pipeline.send_event(Gst.Event.new_eos())
        except Exception:
            pass
        try:
            if self.loop and self.loop.is_running():
                self.loop.quit()
        except Exception:
            pass

    def finalize(self) -> None:
        try:
            if self.pipeline:
                self.pipeline.set_state(Gst.State.NULL)
        except Exception:
            pass
        try:
            self.repo.conn.close()
        except Exception:
            pass
        self.log.info("Stopped")
