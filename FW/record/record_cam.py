#!/usr/bin/env python3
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

# -----------------------------
# 타임존: Asia/Seoul (KST)
# -----------------------------
try:
    from zoneinfo import ZoneInfo
    KST = ZoneInfo("Asia/Seoul")
except Exception:
    KST = timezone(timedelta(hours=9))

# -----------------------------
# GStreamer (Python GI)
# -----------------------------
import gi
gi.require_version("Gst", "1.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gst, GLib


# =============================
# 시간 유틸
# =============================
def now_kst() -> datetime:
    return datetime.now(tz=KST)

def now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)

def iso_kst(dt: datetime) -> str:
    # KST로 보기 좋게 기록
    return dt.astimezone(KST).isoformat(timespec="seconds")

def epoch_ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)

def parse_time_any(s: str) -> int:
    """
    입력 시간을 epoch ms로 변환
    - ISO 문자열: '2026-01-26T03:00:00+09:00'
    - 또는 epoch ms 정수 문자열: '1737837600000'
    """
    s = s.strip()
    if s.isdigit():
        return int(s)
    # ISO 파싱
    dt = datetime.fromisoformat(s)
    return epoch_ms(dt)


# =============================
# v4l2로 웹캠 포맷 추정
# =============================
def detect_mode_v4l2(device: str) -> str:
    """
    v4l2-ctl로 웹캠 출력 포맷을 대략 판단
    우선순위:
      H264 지원 -> h264 (재인코딩 없이 저장, CPU 최소)
      MJPG 지원 -> mjpeg
      그 외 -> raw
    """
    try:
        out = subprocess.check_output(
            ["v4l2-ctl", "-d", device, "--list-formats-ext"],
            text=True, stderr=subprocess.STDOUT
        ).upper()
        if "H264" in out:
            return "h264"
        if "MJPG" in out or "MJPEG" in out:
            return "mjpeg"
        return "raw"
    except Exception:
        return "raw"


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


# =============================
# 설정
# =============================
@dataclass
class Config:
    device: str = "/dev/video0"
    cam_id: str = "cam01"
    root_dir: str = "/mnt/cctv/cam01"

    width: int = 1280 # 1920
    height: int = 720 # 1080
    fps: int = 15

    segment_seconds: int = 300      # 5분
    retention_days: int = 7

    # 디스크 안전장치
    min_free_percent: float = 10.0
    min_free_gb: float = 5.0

    mode: str = "auto"              # auto|h264|mjpeg|raw
    bitrate_kbps: int = 1500 # 3000

    retention_check_interval_sec: int = 600
    disk_check_interval_sec: int = 60


# =============================
# GStreamer 파이프라인 생성
# =============================
def build_pipeline(cfg: Config, session_dir: str, mode: str) -> str:
    max_size_time_ns = cfg.segment_seconds * 1_000_000_000
    fallback_location = os.path.join(session_dir, "seg_%05d.mp4")

    tail = (
        "h264parse config-interval=1 ! "
        "video/x-h264,stream-format=avc,alignment=au ! "
        f"splitmuxsink name=smux muxer-factory=mp4mux "
        f"max-size-time={max_size_time_ns} "
        "max-size-bytes=0 send-keyframe-requests=true "
        f'location="{fallback_location}"'
    )

    enc_x264 = (
        f"x264enc tune=zerolatency speed-preset=superfast bitrate={cfg.bitrate_kbps} "
        f"key-int-max={cfg.fps*2} bframes=0 ! "
    )

    # 중요: 소스는 30fps로 받고(웹캠 지원값), videorate로 cfg.fps로 맞춤
    force_fps = f"videorate ! video/x-raw,framerate={cfg.fps}/1"

    if mode == "mjpeg":
        return (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"image/jpeg,width={cfg.width},height={cfg.height},framerate=30/1 ! "
            "jpegdec ! videoconvert ! "
            f"{force_fps} ! "
            f"{enc_x264}"
            f"{tail}"
        )
    
    elif mode == "h264":
        return (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"video/x-h264,width={cfg.width},height={cfg.height},framerate={cfg.fps}/1 ! "
            "h264parse ! avdec_h264 ! "
            "videoconvert ! "
            f"{force_fps} ! "
            f"{enc_x264}"
            f"{tail}"
        )
    else:
        return (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"video/x-raw,width={cfg.width},height={cfg.height},framerate={cfg.fps}/1 ! "
            "videoconvert ! "
            f"{force_fps} ! "
            f"{enc_x264}"
            f"{tail}"
        )


# =============================
# Recorder: 녹화 + 메타데이터 기록 + 보관정책
# =============================
class Recorder:
    def __init__(self, cfg: Config):
        self.cfg = cfg

        # 세션 폴더: 녹화 시작 시각
        os.makedirs(cfg.root_dir, exist_ok=True)
        self.session_name = now_kst().strftime("%Y%m%d_%H%M%S")
        self.session_dir = os.path.join(cfg.root_dir, self.session_name)
        os.makedirs(self.session_dir, exist_ok=True)

        self.db_path = os.path.join(cfg.root_dir, "metadata.sqlite3")
        self.conn = init_db(self.db_path)

        self.mode = cfg.mode.lower()
        if self.mode == "auto":
            self.mode = detect_mode_v4l2(cfg.device)

        self.pipeline_str = build_pipeline(cfg, self.session_dir, self.mode)

        self.pipeline = None
        self.loop = None
        self._stopping = False

        # fragment_id -> path
        self.fragment_path = {}

        # segment_path -> start_ts_ms (UTC), start_iso (KST)
        self.seg_start = {}

    def log(self, msg: str):
        print(f"[{iso_kst(now_kst())}] {msg}", flush=True)

    # -------- splitmuxsink 파일명 콜백 --------
    def _make_segment_path(self, fragment_id: int) -> str:
        # 파일명 자체에 KST 시각을 박아서, DB가 깨져도 복구 힌트로 사용
        ts = now_kst().strftime("%Y%m%dT%H%M%S%z")
        filename = f"seg_{ts}_{fragment_id:05d}.mp4"
        return os.path.join(self.session_dir, filename)

    def on_format_location(self, splitmux, fragment_id):
        fid = int(fragment_id)
        path = self._make_segment_path(fid)
        self.fragment_path[fid] = path

        # 세그먼트 시작 시각(벽시계 UTC) 기록(열리는 순간)
        # - 실무적으로 시간범위 조회/클립 추출에 충분히 정확
        st_utc = now_utc()
        self.seg_start[path] = (epoch_ms(st_utc), iso_kst(st_utc))
        return path

    def on_format_location_full(self, splitmux, fragment_id, first_sample):
        # first_sample이 제공되더라도, 여기서는 "파일 생성 시각(벽시계)"를 기준으로 통일
        # 더 고급(PTS 기반 보정)이 필요하면 이 지점에서 확장 가능
        return self.on_format_location(splitmux, fragment_id)

    # -------- DB 기록 --------
    def db_insert_open(self, fragment_id: int, path: str):
        start_ts_ms, start_iso = self.seg_start.get(path, (epoch_ms(now_utc()), iso_kst(now_utc())))
        self.conn.execute(
            """INSERT OR IGNORE INTO segments
               (cam_id, session, fragment_id, segment_path, start_ts_ms, start_iso,
                mode, width, height, fps, bitrate_kbps, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (self.cfg.cam_id, self.session_name, fragment_id, path, start_ts_ms, start_iso,
             self.mode, self.cfg.width, self.cfg.height, self.cfg.fps, self.cfg.bitrate_kbps,
             json.dumps({"pipeline": self.pipeline_str}, ensure_ascii=False))
        )
        self.conn.commit()

    def db_update_close(self, path: str):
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

        # duration 계산(가능하면)
        cur = self.conn.execute("SELECT start_ts_ms FROM segments WHERE segment_path=?", (path,))
        row = cur.fetchone()
        duration_ms = None
        if row:
            duration_ms = max(0, end_ts_ms - int(row[0]))

        self.conn.execute(
            """UPDATE segments
               SET end_ts_ms=?, end_iso=?, file_size_bytes=?, duration_ms=?
               WHERE segment_path=?""",
            (end_ts_ms, end_iso, size, duration_ms, path)
        )
        self.conn.commit()

    def db_mark_deleted(self, path: str, reason: str):
        self.conn.execute(
            """UPDATE segments
               SET deleted_at_ms=?, delete_reason=?
               WHERE segment_path=?""",
            (epoch_ms(now_utc()), reason, path)
        )
        self.conn.commit()

    # -------- 보관/디스크 정책 --------
    def disk_free_stats(self):
        usage = shutil.disk_usage(self.cfg.root_dir)
        free_percent = (usage.free / usage.total * 100.0) if usage.total else 0.0
        free_gb = usage.free / (1024 ** 3)
        return free_percent, free_gb

    def enforce_retention(self):
        cutoff_ms = epoch_ms(now_utc() - timedelta(days=self.cfg.retention_days))

        cur = self.conn.execute(
            """SELECT segment_path, start_ts_ms
               FROM segments
               WHERE deleted_at_ms IS NULL
               ORDER BY start_ts_ms ASC"""
        )

        deleted = 0
        for path, st_ms in cur.fetchall():
            if int(st_ms) >= cutoff_ms:
                break
            if os.path.exists(path):
                try:
                    os.remove(path)
                    self.db_mark_deleted(path, "retention")
                    deleted += 1
                except Exception:
                    continue
            else:
                self.db_mark_deleted(path, "missing")
                deleted += 1

        if deleted:
            self.log(f"보관정책 삭제: {deleted}개")
        return True

    def oldest_deletable(self, limit: int = 50):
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

    def enforce_disk_safety(self):
        free_percent, free_gb = self.disk_free_stats()
        if free_percent >= self.cfg.min_free_percent and free_gb >= self.cfg.min_free_gb:
            return True

        self.log(f"디스크 부족: free={free_percent:.2f}% / {free_gb:.2f}GB (임계치 {self.cfg.min_free_percent}% / {self.cfg.min_free_gb}GB)")

        deleted = 0
        while True:
            free_percent, free_gb = self.disk_free_stats()
            if free_percent >= self.cfg.min_free_percent and free_gb >= self.cfg.min_free_gb:
                break

            candidates = self.oldest_deletable(limit=20)
            if not candidates:
                self.log("삭제 가능한 세그먼트가 없어 디스크 복구 불가")
                break

            for path in candidates:
                if os.path.exists(path):
                    try:
                        os.remove(path)
                        self.db_mark_deleted(path, "low_disk")
                        deleted += 1
                    except Exception:
                        continue
                else:
                    self.db_mark_deleted(path, "missing")
                    deleted += 1

                free_percent, free_gb = self.disk_free_stats()
                if free_percent >= self.cfg.min_free_percent and free_gb >= self.cfg.min_free_gb:
                    break

            if deleted > 2000:
                self.log("보호장치: 삭제가 과도하여 루프 중단")
                break

        if deleted:
            self.log(f"디스크 임계치 복구 삭제: {deleted}개")
        return True

    # -------- GStreamer 버스 메시지 --------
    def get_location_from_structure(self, s):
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
            self.log(f"GST ERROR: {err} | debug={debug}")
            self.stop()
            return

        if t == Gst.MessageType.EOS:
            self.log("GST EOS 수신")
            self.stop()
            return

        if t == Gst.MessageType.ELEMENT:
            s = message.get_structure()
            if not s:
                return
            name = s.get_name().lower()

            if "fragment-opened" in name:
                loc = self.get_location_from_structure(s)
                if loc:
                    # fragment_id를 모르더라도 path 기준으로 open 기록
                    # fragment_id는 format-location에서 기록한 값 사용(가능한 경우)
                    fid = None
                    # loc이 fragment_path에 있으면 역으로 fid 찾기
                    for k, v in self.fragment_path.items():
                        if v == loc:
                            fid = k
                            break
                    self.db_insert_open(fid if fid is not None else -1, loc)
                    self.log(f"세그먼트 시작: {loc}")
                return

            if "fragment-closed" in name:
                loc = self.get_location_from_structure(s)
                if loc:
                    self.db_update_close(loc)
                    self.log(f"세그먼트 종료: {loc}")
                return

    def start(self):
        Gst.init(None)
        self.loop = GLib.MainLoop()

        self.log(f"세션 폴더: {self.session_dir}")
        self.log(f"DB: {self.db_path}")
        self.log(f"모드: {self.mode}")
        self.log(f"파이프라인: {self.pipeline_str}")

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
                self.log("splitmuxsink 파일명 콜백 연결 완료")
            else:
                self.log("주의: 파일명 콜백 연결 실패(기본 location 패턴으로 저장됨)")

        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self.on_bus_message)

        GLib.timeout_add_seconds(self.cfg.retention_check_interval_sec, self.enforce_retention)
        GLib.timeout_add_seconds(self.cfg.disk_check_interval_sec, self.enforce_disk_safety)

        # 시작 전 1회 점검
        self.enforce_retention()
        self.enforce_disk_safety()

        ret = self.pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            self.log("파이프라인 PLAYING 전환 실패")
            self.stop()
            return

        def _sig_handler(signum, frame):
            self.log(f"시그널 {signum} 수신 -> 종료")
            self.stop()

        signal.signal(signal.SIGINT, _sig_handler)
        signal.signal(signal.SIGTERM, _sig_handler)

        self.log("녹화 시작")
        try:
            self.loop.run()
        finally:
            self.finalize()

    def stop(self):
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

    def finalize(self):
        try:
            if self.pipeline:
                self.pipeline.set_state(Gst.State.NULL)
        except Exception:
            pass
        try:
            self.conn.close()
        except Exception:
            pass
        self.log("종료 완료")


# =============================
# 클립 추출: 시간 범위 → 세그먼트 조회 → 정확 추출 → concat
# =============================
def ensure_ffmpeg():
    for cmd in ("ffmpeg", "ffprobe"):
        if shutil.which(cmd) is None:
            raise RuntimeError(f"{cmd}가 없습니다. 설치: sudo apt-get install -y ffmpeg")

def ffprobe_duration_sec(path: str) -> float:
    # duration(초) 가져오기
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        text=True, capture_output=True
    )
    if p.returncode != 0:
        return 0.0
    try:
        return float(p.stdout.strip())
    except Exception:
        return 0.0

def extract_clip(db_path: str, cam_id: str, start_ms: int, end_ms: int, out_path: str, temp_dir: str, reencode: bool = True):
    """
    - start_ms/end_ms: UTC epoch ms 기준(정수)
    - reencode=True: 프레임 단위 정확(권장)
    """
    ensure_ffmpeg()
    os.makedirs(temp_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)

    # 겹치는 세그먼트 조회(삭제된 건 제외)
    rows = conn.execute(
        """SELECT segment_path, start_ts_ms, end_ts_ms
           FROM segments
           WHERE cam_id=?
             AND deleted_at_ms IS NULL
             AND start_ts_ms < ?
             AND (end_ts_ms IS NULL OR end_ts_ms > ?)
           ORDER BY start_ts_ms ASC""",
        (cam_id, end_ms, start_ms)
    ).fetchall()

    if not rows:
        raise RuntimeError("해당 시간 범위와 겹치는 세그먼트가 없습니다.")

    parts = []
    for i, (seg_path, seg_start_ms, seg_end_ms) in enumerate(rows, start=1):
        if not os.path.exists(seg_path):
            continue

        seg_start_ms = int(seg_start_ms)
        seg_end_ms = int(seg_end_ms) if seg_end_ms is not None else None

        # seg_end_ms가 없으면(녹화 중이거나 누락) ffprobe duration으로 보정
        if seg_end_ms is None:
            dur = ffprobe_duration_sec(seg_path)
            seg_end_ms = seg_start_ms + int(dur * 1000)

        # 이 세그먼트에서 잘라낼 구간(초 단위 offset)
        cut_start_ms = max(start_ms, seg_start_ms)
        cut_end_ms = min(end_ms, seg_end_ms)

        if cut_end_ms <= cut_start_ms:
            continue

        offset_start = (cut_start_ms - seg_start_ms) / 1000.0
        offset_end = (cut_end_ms - seg_start_ms) / 1000.0

        part_path = os.path.join(temp_dir, f"part_{i:03d}.mp4")

        if reencode:
            # 정확 모드(입력 뒤 -ss/-to): 프레임 단위 정확, 다소 느림
            cmd = [
                "ffmpeg", "-hide_banner", "-y",
                "-i", seg_path,
                "-ss", f"{offset_start:.3f}",
                "-to", f"{offset_end:.3f}",
                "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-movflags", "+faststart",
                part_path
            ]
        else:
            # 빠른 모드(키프레임 제약으로 정확도 떨어질 수 있음)
            cmd = [
                "ffmpeg", "-hide_banner", "-y",
                "-ss", f"{offset_start:.3f}",
                "-to", f"{offset_end:.3f}",
                "-i", seg_path,
                "-an", "-c", "copy",
                part_path
            ]

        r = subprocess.run(cmd, text=True, capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg 실패:\n{r.stderr}")

        parts.append(part_path)

    if not parts:
        raise RuntimeError("추출 가능한 세그먼트 파트가 없습니다(파일 누락 등).")

    # 파트가 1개면 그대로 출력
    if len(parts) == 1:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        shutil.copy2(parts[0], out_path)
        return out_path

    # concat demuxer로 합치기(같은 인코딩 설정이면 copy로 대부분 성공)
    list_path = os.path.join(temp_dir, "concat_list.txt")
    with open(list_path, "w", encoding="utf-8") as f:
        for p in parts:
            f.write(f"file '{p}'\n")

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    cmd_concat = [
        "ffmpeg", "-hide_banner", "-y",
        "-f", "concat", "-safe", "0",
        "-i", list_path,
        "-c", "copy",
        out_path
    ]
    r = subprocess.run(cmd_concat, text=True, capture_output=True)
    if r.returncode == 0:
        return out_path

    # copy concat이 실패하면(환경/코덱 파라미터 차이), concat filter로 재인코딩
    # (파트 수가 많으면 시간이 더 걸립니다)
    inputs = []
    filt = []
    for idx, p in enumerate(parts):
        inputs += ["-i", p]
    # [0:v][1:v]... concat=n=...:v=1:a=0
    vlabels = "".join([f"[{i}:v]" for i in range(len(parts))])
    filter_complex = f"{vlabels}concat=n={len(parts)}:v=1:a=0[v]"
    cmd_fallback = ["ffmpeg", "-hide_banner", "-y", *inputs,
                    "-filter_complex", filter_complex,
                    "-map", "[v]",
                    "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-movflags", "+faststart",
                    out_path]
    r2 = subprocess.run(cmd_fallback, text=True, capture_output=True)
    if r2.returncode != 0:
        raise RuntimeError(f"concat fallback 실패:\n{r2.stderr}")

    return out_path


# =============================
# CLI
# =============================
def build_parser():
    p = argparse.ArgumentParser(description="USB CCTV Recorder + Time-range Clip Extractor")
    sub = p.add_subparsers(dest="cmd")

    # record
    r = sub.add_parser("record", help="녹화 시작")
    r.add_argument("--device", default="/dev/video0")
    r.add_argument("--cam-id", default="cam01")
    r.add_argument("--root", default="/mnt/cctv/cam01")
    r.add_argument("--width", type=int, default=1280) # 1920
    r.add_argument("--height", type=int, default=720) # 1080
    r.add_argument("--fps", type=int, default=15)
    r.add_argument("--segment-seconds", type=int, default=300)
    r.add_argument("--retention-days", type=int, default=7)
    r.add_argument("--min-free-percent", type=float, default=10.0)
    r.add_argument("--min-free-gb", type=float, default=5.0)
    r.add_argument("--mode", default="auto")  # auto|h264|mjpeg|raw
    r.add_argument("--bitrate-kbps", type=int, default=1500) # 3000

    # extract
    e = sub.add_parser("extract", help="시간 범위로 클립 추출")
    e.add_argument("--root", default="/mnt/cctv/cam01", help="metadata.sqlite3가 있는 루트")
    e.add_argument("--cam-id", default="cam01")
    e.add_argument("--start", required=True, help="ISO(권장) 또는 epoch ms")
    e.add_argument("--end", required=True, help="ISO(권장) 또는 epoch ms")
    e.add_argument("--out", required=True, help="출력 mp4 경로")
    e.add_argument("--temp-dir", default="/tmp/cctv_clip", help="임시 파트 저장 폴더")
    e.add_argument("--fast", action="store_true", help="빠른 컷(정확도 낮을 수 있음, -c copy)")

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.cmd is None:
        parser.print_help()
        sys.exit(2)

    if args.cmd == "record":
        cfg = Config(
            device=args.device,
            cam_id=args.cam_id,
            root_dir=args.root,
            width=args.width,
            height=args.height,
            fps=args.fps,
            segment_seconds=args.segment_seconds,
            retention_days=args.retention_days,
            min_free_percent=args.min_free_percent,
            min_free_gb=args.min_free_gb,
            mode=args.mode,
            bitrate_kbps=args.bitrate_kbps,
        )
        rec = Recorder(cfg)
        rec.start()
        return

    if args.cmd == "extract":
        start_ms = parse_time_any(args.start)
        end_ms = parse_time_any(args.end)
        if end_ms <= start_ms:
            raise RuntimeError("end는 start보다 커야 합니다.")

        db_path = os.path.join(args.root, "metadata.sqlite3")
        out = extract_clip(
            db_path=db_path,
            cam_id=args.cam_id,
            start_ms=start_ms,
            end_ms=end_ms,
            out_path=args.out,
            temp_dir=args.temp_dir,
            reencode=(not args.fast)
        )

        print(f"클립 생성 완료: {out}")
        return


if __name__ == "__main__":
    main()
