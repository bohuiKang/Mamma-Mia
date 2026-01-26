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


@dataclass
class Config:
    # 장치/식별자
    device: str = "/dev/video0"
    cam_id: str = "cam01"

    # 저장 경로 (SSD 마운트 권장)
    root_dir: str = "/mnt/ssd/cam01"

    # 영상 설정 (프로젝트 권장 기본값)
    width: int = 1920
    height: int = 1080
    fps: int = 15

    # 세그먼트 분할 (초)
    segment_seconds: int = 300  # 5분

    # 보관 정책 (일)
    retention_days: int = 7

    # 디스크 안전장치
    min_free_percent: float = 10.0  # 남은 용량이 10% 미만이면 강제 삭제
    min_free_gb: float = 5.0        # 남은 용량이 5GB 미만이면 강제 삭제(선택적)

    # 인코딩/모드
    mode: str = "auto"              # auto | h264 | mjpeg | raw
    bitrate_kbps: int = 3000        # x264enc 비트레이트(kbps) - mjpeg/raw에서 사용

    # 주기 작업
    retention_check_interval_sec: int = 600  # 10분마다 보관정책 실행
    disk_check_interval_sec: int = 60        # 1분마다 디스크 여유 확인


def now_kst() -> datetime:
    return datetime.now(tz=KST)


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def parse_iso(s: str) -> datetime:
    # ISO 문자열을 datetime으로 파싱 (타임존 포함을 가정)
    return datetime.fromisoformat(s)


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
        # 판단 실패 시 호환성 높은 raw로 기본 설정
        return "raw"


def ensure_dirs(cfg: Config) -> str:
    # 세션 폴더: 녹화 시작 시각으로 생성
    session = now_kst().strftime("%Y%m%d_%H%M%S")
    session_dir = os.path.join(cfg.root_dir, session)
    os.makedirs(session_dir, exist_ok=True)
    return session_dir


def init_db(db_path: str):
    """
    SQLite 메타데이터 DB 초기화
    - 운영 편의상 삭제 이력도 남김(deleted_at, delete_reason)
    """
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS segments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cam_id TEXT NOT NULL,
        session TEXT NOT NULL,

        segment_path TEXT NOT NULL,
        opened_at TEXT NOT NULL,      -- 세그먼트 생성(열림) 시각 (KST ISO)
        closed_at TEXT,              -- 세그먼트 종료(닫힘) 시각 (KST ISO)

        file_size_bytes INTEGER,
        mode TEXT,
        width INTEGER,
        height INTEGER,
        fps INTEGER,
        bitrate_kbps INTEGER,

        deleted_at TEXT,             -- 삭제 시각 (KST ISO)
        delete_reason TEXT,          -- retention | low_disk | manual | missing 등

        notes TEXT                   -- 추적용(파이프라인 문자열 등)
    );
    """)

    conn.execute("CREATE INDEX IF NOT EXISTS idx_segments_cam_opened ON segments(cam_id, opened_at);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_segments_closed ON segments(closed_at);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_segments_deleted ON segments(deleted_at);")
    conn.commit()
    return conn


def build_pipeline(cfg: Config, session_dir: str, mode: str) -> str:
    """
    splitmuxsink 기반 분할 녹화 파이프라인 생성
    - splitmuxsink에는 기본 location을 설정하되,
      Python에서 format-location(또는 format-location-full) 신호를 연결해
      '시각이 포함된 파일명'으로 강제합니다.
    """
    max_size_time_ns = cfg.segment_seconds * 1_000_000_000  # splitmuxsink는 ns 단위

    # 기본 location (신호 연결 실패 시 fallback)
    fallback_location = os.path.join(session_dir, "seg_%05d.mp4")

    # 공통 tail: h264parse -> queue -> splitmuxsink
    tail = (
        "h264parse config-interval=1 ! queue ! "
        f"splitmuxsink name=smux muxer=qtmux max-size-time={max_size_time_ns} "
        f'location="{fallback_location}"'
    )

    if mode == "h264":
        # 웹캠이 H.264를 직접 내보내는 경우(재인코딩 없음)
        pipeline = (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"video/x-h264,width={cfg.width},height={cfg.height},framerate={cfg.fps}/1 ! "
            f"{tail}"
        )
    elif mode == "mjpeg":
        # MJPEG 출력인 경우: jpegdec 후 x264enc
        pipeline = (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"image/jpeg,width={cfg.width},height={cfg.height},framerate={cfg.fps}/1 ! "
            "jpegdec ! videoconvert ! queue ! "
            f"x264enc tune=zerolatency speed-preset=veryfast bitrate={cfg.bitrate_kbps} "
            f"key-int-max={cfg.fps*2} bframes=0 ! "
            f"{tail}"
        )
    else:
        # RAW 출력인 경우: videoconvert 후 x264enc
        pipeline = (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"video/x-raw,width={cfg.width},height={cfg.height},framerate={cfg.fps}/1 ! "
            "videoconvert ! queue ! "
            f"x264enc tune=zerolatency speed-preset=veryfast bitrate={cfg.bitrate_kbps} "
            f"key-int-max={cfg.fps*2} bframes=0 ! "
            f"{tail}"
        )

    return pipeline


class Recorder:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.session_dir = ensure_dirs(cfg)
        self.session_name = os.path.basename(self.session_dir)

        self.db_path = os.path.join(cfg.root_dir, "metadata.sqlite3")
        self.conn = init_db(self.db_path)

        self.mode = cfg.mode.lower()
        if self.mode == "auto":
            self.mode = detect_mode_v4l2(cfg.device)

        self.pipeline_str = build_pipeline(cfg, self.session_dir, self.mode)

        self.pipeline = None
        self.loop = None
        self._stopping = False

        # splitmuxsink format-location에서 생성한 fragment_id -> path 매핑
        self.fragment_to_path = {}

        # segment_path -> opened_at 추정치(파일명 생성 시각 기준)
        self.path_opened_est = {}

    def log(self, msg: str):
        print(f"[{iso(now_kst())}] {msg}", flush=True)

    # -----------------------------
    # splitmuxsink 파일명 콜백
    # -----------------------------
    def _make_segment_path(self, fragment_id: int) -> str:
        """
        파일명에 시작 시각을 넣어서,
        DB가 잠깐 깨져도 파일만 보고 시간대를 역추정 가능하게 만듭니다.
        """
        ts = now_kst().strftime("%Y%m%dT%H%M%S%z")  # 예: 20260126T043012+0900
        filename = f"seg_{ts}_{fragment_id:05d}.mp4"
        return os.path.join(self.session_dir, filename)

    def on_format_location(self, splitmux, fragment_id):
        # format-location: (splitmux, fragment_id) -> location
        path = self._make_segment_path(int(fragment_id))
        opened_est = iso(now_kst())

        self.fragment_to_path[int(fragment_id)] = path
        self.path_opened_est[path] = opened_est

        return path

    def on_format_location_full(self, splitmux, fragment_id, first_sample):
        # format-location-full: (splitmux, fragment_id, first_sample) -> location
        # first_sample은 여기서는 사용하지 않음
        return self.on_format_location(splitmux, fragment_id)

    # -----------------------------
    # Gst Bus 메시지 처리
    # -----------------------------
    def _get_location_from_structure(self, s):
        # splitmuxsink-fragment-opened/closed 메시지에서 location 얻기
        for key in ("location", "filename", "path"):
            try:
                if s.has_field(key):
                    v = s.get_value(key)
                    if isinstance(v, str) and v:
                        return v
            except Exception:
                continue
        return None

    def _safe_stat_size(self, path: str):
        # close 메시지가 먼저 오고 파일 flush가 약간 늦는 경우가 있어 재시도
        for _ in range(6):
            try:
                return os.path.getsize(path)
            except FileNotFoundError:
                time.sleep(0.2)
            except Exception:
                break
        return None

    def _db_row_exists(self, path: str) -> bool:
        cur = self.conn.execute("SELECT 1 FROM segments WHERE segment_path=? LIMIT 1", (path,))
        return cur.fetchone() is not None

    def _db_insert_open(self, path: str, opened_at: str):
        if self._db_row_exists(path):
            return
        self.conn.execute(
            """INSERT INTO segments
               (cam_id, session, segment_path, opened_at, mode, width, height, fps, bitrate_kbps, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (self.cfg.cam_id, self.session_name, path, opened_at, self.mode,
             self.cfg.width, self.cfg.height, self.cfg.fps, self.cfg.bitrate_kbps,
             json.dumps({"pipeline": self.pipeline_str}, ensure_ascii=False))
        )
        self.conn.commit()

    def _db_update_close(self, path: str, closed_at: str, size_bytes):
        self.conn.execute(
            """UPDATE segments
               SET closed_at = ?, file_size_bytes = ?
               WHERE segment_path = ?""",
            (closed_at, size_bytes, path)
        )
        self.conn.commit()

    def _db_mark_deleted(self, path: str, reason: str):
        self.conn.execute(
            """UPDATE segments
               SET deleted_at = ?, delete_reason = ?
               WHERE segment_path = ?""",
            (iso(now_kst()), reason, path)
        )
        self.conn.commit()

    def _db_oldest_deletable(self, limit: int = 50):
        """
        삭제 대상(이미 닫혔고, 아직 삭제 처리 안 된 파일) 중 가장 오래된 것부터 가져옴
        """
        cur = self.conn.execute(
            """SELECT segment_path
               FROM segments
               WHERE closed_at IS NOT NULL
                 AND deleted_at IS NULL
               ORDER BY opened_at ASC
               LIMIT ?""",
            (limit,)
        )
        return [row[0] for row in cur.fetchall()]

    def on_bus_message(self, bus, message):
        mtype = message.type

        if mtype == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            self.log(f"GST ERROR: {err} | debug={debug}")
            self.stop()
            return

        if mtype == Gst.MessageType.EOS:
            self.log("GST EOS 수신")
            self.stop()
            return

        if mtype == Gst.MessageType.ELEMENT:
            s = message.get_structure()
            if not s:
                return
            name = s.get_name().lower()

            # splitmuxsink는 파일 열림/닫힘 시 element 메시지를 보냄
            if "fragment-opened" in name:
                location = self._get_location_from_structure(s)
                if location:
                    opened_at = self.path_opened_est.get(location, iso(now_kst()))
                    self._db_insert_open(location, opened_at)
                    self.log(f"세그먼트 시작: {location}")
                return

            if "fragment-closed" in name:
                location = self._get_location_from_structure(s)
                if location:
                    closed_at = iso(now_kst())
                    size = self._safe_stat_size(location)
                    # DB에 close 반영 (row가 없을 수도 있으므로 open도 보장)
                    opened_at = self.path_opened_est.get(location, iso(now_kst()))
                    self._db_insert_open(location, opened_at)
                    self._db_update_close(location, closed_at, size)
                    self.log(f"세그먼트 종료: {location} size={size}")
                return

    # -----------------------------
    # 보관 정책(7일) + 디스크 임계치 삭제
    # -----------------------------
    def _disk_free_stats(self):
        """
        root_dir이 올라간 파일시스템 기준으로 용량 체크
        """
        usage = shutil.disk_usage(self.cfg.root_dir)
        total = usage.total
        free = usage.free
        free_percent = (free / total * 100.0) if total else 0.0
        free_gb = free / (1024 ** 3)
        return free_percent, free_gb

    def enforce_retention(self):
        """
        보관 정책: opened_at 기준으로 retention_days 초과면 삭제 처리
        """
        cutoff = now_kst() - timedelta(days=self.cfg.retention_days)

        cur = self.conn.execute(
            """SELECT segment_path, opened_at
               FROM segments
               WHERE deleted_at IS NULL
               ORDER BY opened_at ASC"""
        )

        deleted = 0
        for path, opened_at_str in cur.fetchall():
            try:
                opened_at = parse_iso(opened_at_str)
            except Exception:
                # 파싱 실패 시 파일 mtime 기준으로라도 정리
                opened_at = None

            if opened_at and opened_at >= cutoff:
                # 오래된 순으로 보고 있으니 여기서 중단 가능
                break

            # 파일 삭제 시도
            if os.path.exists(path):
                try:
                    os.remove(path)
                    self._db_mark_deleted(path, "retention")
                    deleted += 1
                except Exception:
                    # 삭제 실패는 다음 주기에 재시도
                    continue
            else:
                # 파일이 이미 없으면 DB만 정리(누락으로 표시)
                self._db_mark_deleted(path, "missing")
                deleted += 1

        if deleted:
            self.log(f"보관정책 삭제: {deleted}개")
        return True  # GLib timeout 유지

    def enforce_disk_safety(self):
        """
        디스크 여유공간이 임계치 미만이면,
        가장 오래된 세그먼트부터 삭제하여 임계치 이상으로 복구
        """
        free_percent, free_gb = self._disk_free_stats()
        if free_percent >= self.cfg.min_free_percent and free_gb >= self.cfg.min_free_gb:
            return True  # 문제 없음

        self.log(
            f"디스크 부족 감지: free={free_percent:.2f}% / {free_gb:.2f}GB "
            f"(임계치 {self.cfg.min_free_percent:.2f}% / {self.cfg.min_free_gb:.2f}GB)"
        )

        # 삭제 루프: 임계치 회복할 때까지 오래된 파일부터 삭제
        deleted = 0
        while True:
            free_percent, free_gb = self._disk_free_stats()
            if free_percent >= self.cfg.min_free_percent and free_gb >= self.cfg.min_free_gb:
                break

            candidates = self._db_oldest_deletable(limit=20)
            if not candidates:
                # 더 이상 지울 게 없으면 종료
                self.log("삭제 가능한 세그먼트가 없어 디스크 임계치 복구 불가")
                break

            for path in candidates:
                if os.path.exists(path):
                    try:
                        os.remove(path)
                        self._db_mark_deleted(path, "low_disk")
                        deleted += 1
                    except Exception:
                        continue
                else:
                    self._db_mark_deleted(path, "missing")
                    deleted += 1

                free_percent, free_gb = self._disk_free_stats()
                if free_percent >= self.cfg.min_free_percent and free_gb >= self.cfg.min_free_gb:
                    break

            # 과도한 루프 방지
            if deleted > 2000:
                self.log("삭제가 과도하게 발생하여 루프 중단(보호장치)")
                break

        if deleted:
            self.log(f"디스크 임계치 복구를 위해 삭제: {deleted}개")
        return True  # GLib timeout 유지

    # -----------------------------
    # 실행/종료
    # -----------------------------
    def start(self):
        Gst.init(None)
        self.loop = GLib.MainLoop()

        self.log(f"세션 폴더: {self.session_dir}")
        self.log(f"DB: {self.db_path}")
        self.log(f"모드: {self.mode}")
        self.log(f"파이프라인: {self.pipeline_str}")

        self.pipeline = Gst.parse_launch(self.pipeline_str)

        # splitmuxsink 엘리먼트 가져오기
        smux = self.pipeline.get_by_name("smux")
        if smux:
            # (옵션) splitmuxsink가 키프레임을 요청하도록 시도 (버전/플러그인에 따라 없을 수 있어 try)
            try:
                smux.set_property("send-keyframe-requests", True)
            except Exception:
                pass

            # 파일명 콜백 연결: format-location-full 우선, 실패하면 format-location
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
                self.log("splitmuxsink 파일명 콜백(format-location) 연결 완료")
            else:
                self.log("주의: 파일명 콜백 연결 실패 -> fallback location 패턴으로 저장됩니다")

        # 버스 메시지 감시
        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self.on_bus_message)

        # 주기 작업 등록
        GLib.timeout_add_seconds(self.cfg.retention_check_interval_sec, self.enforce_retention)
        GLib.timeout_add_seconds(self.cfg.disk_check_interval_sec, self.enforce_disk_safety)

        # 시작 전 1회 정리(선택)
        self.enforce_retention()
        self.enforce_disk_safety()

        # 파이프라인 시작
        ret = self.pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            self.log("파이프라인 PLAYING 전환 실패")
            self.stop()
            return

        # 시그널 처리
        def _sig_handler(signum, frame):
            self.log(f"시그널 {signum} 수신 -> 종료 처리")
            self.stop()

        signal.signal(signal.SIGINT, _sig_handler)
        signal.signal(signal.SIGTERM, _sig_handler)

        self.log("녹화 시작")
        try:
            self.loop.run()
        finally:
            self._finalize()

    def stop(self):
        if self._stopping:
            return
        self._stopping = True

        # MP4가 정상적으로 마무리되도록 EOS를 보내고 루프 종료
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

    def _finalize(self):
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


def parse_args(argv) -> Config:
    """
    간단한 인자 파서(프로젝트용)
    """
    cfg = Config()
    it = iter(argv[1:])
    for a in it:
        if a == "--device":
            cfg.device = next(it)
        elif a == "--cam-id":
            cfg.cam_id = next(it)
        elif a == "--root":
            cfg.root_dir = next(it)
        elif a == "--width":
            cfg.width = int(next(it))
        elif a == "--height":
            cfg.height = int(next(it))
        elif a == "--fps":
            cfg.fps = int(next(it))
        elif a == "--segment-seconds":
            cfg.segment_seconds = int(next(it))
        elif a == "--retention-days":
            cfg.retention_days = int(next(it))
        elif a == "--mode":
            cfg.mode = next(it)  # auto|h264|mjpeg|raw
        elif a == "--bitrate-kbps":
            cfg.bitrate_kbps = int(next(it))
        elif a == "--min-free-percent":
            cfg.min_free_percent = float(next(it))
        elif a == "--min-free-gb":
            cfg.min_free_gb = float(next(it))
        elif a == "--retention-interval":
            cfg.retention_check_interval_sec = int(next(it))
        elif a == "--disk-interval":
            cfg.disk_check_interval_sec = int(next(it))
        else:
            print(f"알 수 없는 인자: {a}", file=sys.stderr)
            sys.exit(2)
    return cfg


def main():
    cfg = parse_args(sys.argv)
    os.makedirs(cfg.root_dir, exist_ok=True)
    rec = Recorder(cfg)
    rec.start()


if __name__ == "__main__":
    main()
