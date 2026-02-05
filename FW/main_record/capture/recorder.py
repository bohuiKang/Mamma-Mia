from __future__ import annotations
import json
import os
import signal
import time
from typing import Dict, Tuple, Optional
from pathlib import Path

import gi
gi.require_version("Gst", "1.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gst, GLib

from fw_config import Config
from fw_db.schema import init_db, open_db
from fw_db.repo import SegmentRepo
from gst.pipelines import build_record_pipeline, resolve_mode
from maintenance.cleanup import enforce_retention, enforce_disk_safety
from fw_utils.fw_time import now_kst, now_utc, iso_kst, epoch_ms
from fw_utils.fw_log import get_logger

class Recorder:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.log = get_logger("cctv.recorder")

        # 세션 디렉토리 생성
        os.makedirs(cfg.root_dir, exist_ok=True)
        self.session_name = now_kst().strftime("%Y%m%d_%H%M%S")
        self.session_dir = os.path.join(cfg.root_dir, self.session_name)
        os.makedirs(self.session_dir, exist_ok=True)

        # DB 생성 또는 connect
        self.db_path = str((Path(__file__).resolve().parents[2] / "instance" / "edge_system.db"))
        conn = open_db(self.db_path)
        # REPO 준비
        self.repo = SegmentRepo(conn)
        
        # mode 확정
        self.mode = resolve_mode(cfg)
        self.target_fps = cfg.raw_fps if self.mode == "raw" else cfg.source_native_fps

        self.pipeline_str = build_record_pipeline(cfg, session_dir=self.session_dir, mode=self.mode)

        # 자료형 
        self.pipeline: Optional[Gst.Pipeline] = None # 초기에는 값 없으니까 None으로 담음
        self.loop: Optional[GLib.MainLoop] = None
        self._stopping = False

        # 세그먼트 번호, 경로
        self.fragment_path: Dict[int, str] = {}
        # path를 fid로 
        self.path_to_fid: Dict[str, int] = {}
        # path, (시작시간, 사용자 확인용 시작 시간)
        self.seg_start: Dict[str, Tuple[int, str]] = {}

    # ---------- splitmuxsink location callback ----------
    # /mnt/cctv/cam01/20260129_021000/seg_20260129T021015+0900_00003.mp4
    # 경로 만들기
    def _make_segment_path(self, fragment_id: int) -> str:
        ts = now_kst().strftime("%Y%m%dT%H%M%S%z")
        filename = f"seg_{ts}_{fragment_id:05d}.mp4"
        return os.path.join(self.session_dir, filename)

    # 새 파일을 열기 직전 호출됨
    def on_format_location(self, splitmux, fragment_id): # 신호 콜백이 정해져서 이렇게 정의함
        fid = int(fragment_id)
        path = self._make_segment_path(fid) # 새 파일 경로 생성
        self.fragment_path[fid] = path # 매핑 저장
        self.path_to_fid[path] = fid # path 를 fid로 
        st_utc = now_utc()
        self.seg_start[path] = (epoch_ms(st_utc), iso_kst(st_utc))
        return path

    # 호환성을 위해 정의 on_format_location과 같은 역할
    def on_format_location_full(self, splitmux, fragment_id, first_sample): # 신호 콜백이 정해져서 이렇게 정의함
        return self.on_format_location(splitmux, fragment_id)

    # ---------- DB helpers ----------
    # repo의 함수들에 값 넣기 과정임
    def _db_insert_open(self, fragment_id: int, path: str) -> None:
        segment_start_ts_ms, start_iso = self.seg_start.get(path, (epoch_ms(now_utc()), iso_kst(now_utc())))
        notes = json.dumps({"pipeline": self.pipeline_str}, ensure_ascii=False)

        self.repo.insert_open(
            cctv_id=self.cfg.cctv_id,
            session=self.session_name,
            fragment_id=fragment_id,
            path=path,
            segment_start_ts_ms=segment_start_ts_ms,
            start_iso=start_iso,
            mode=self.mode,
            width=self.cfg.width,
            height=self.cfg.height,
            source_native_fps=self.target_fps,
            bitrate_kbps=self.cfg.bitrate_kbps,
            notes=notes,
        )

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

    # ---------- bus messages ----------
    # 호환성 때문에 _get_location_from_structure 따로 환경/ 플러그인 버전에 따라 같은 이벤트라도 필드명이 다를 수 있어서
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

        # 파이프라인 에서 치명적 오류 나서 녹화 종료
        if t == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            self.log.error("GST ERROR: %s | debug=%s", err, debug)
            if self.loop and self.loop.is_running():
                self.loop.quit()
            return
        
        # 스트림 끝났다
        if t == Gst.MessageType.EOS:
            self.log.info("GST EOS received")
            if self.loop and self.loop.is_running():
                self.loop.quit()
            return
            

        # element는 추가 정보가 들어옴
        if t == Gst.MessageType.ELEMENT:
            s = message.get_structure()
            if not s:
                return
            # 이벤트 이름
            name = s.get_name().lower()

            # 세그먼트 열고 쓰기 시작 splitmuxsink가
            if "fragment-opened" in name:
                # 경로 뽑고
                loc = self._get_location_from_structure(s)
                if not loc:
                    self.log.warning("fragment-opened but no location field: %s", s.to_string())
                    return
                
                fid = self.path_to_fid.get(loc, -1)
                # db에 저장
                self._db_insert_open(fid, loc)
                # 로그 남김
                self.log.info("Segment opened: %s", loc)
                return
            # 세그먼트 닫힘
            if "fragment-closed" in name:
                loc = self._get_location_from_structure(s)
                if not loc:
                    self.log.warning("fragment-closed but no location field: %s", s.to_string())
                    return
                
                # db에 기록 
                self._db_update_close(loc)
                # log 남김
                self.log.info("Segment closed: %s", loc)
                return

    # ---------- lifecycle ----------
    # gstreamer 준비(녹화 준비)
    def start(self) -> None:
        Gst.init(None) # GStreamer 내부 초기화
        self.loop = GLib.MainLoop() # GStreamer bus watch(신호)처리를 돌릴 이벤트 루프

        # 세션/db/파이프라인 정보 로그
        self.log.info("Session dir: %s", self.session_dir)
        self.log.info("DB: %s", self.db_path)
        self.log.info("Mode: %s", self.mode)
        self.log.info("Pipeline: %s", self.pipeline_str)

        # pipline 생성
        self.pipeline = Gst.parse_launch(self.pipeline_str)

        # splitmuxsink 콜백 연결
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
        # bus watch + message 콜백 연결
        bus = self.pipeline.get_bus() # 파이프라인 버스 가져오기
        bus.add_signal_watch() # GLib 메인루프에서 bus 메시지를 signal로 받을 수 있게 감시 켜기
        bus.connect("message", self.on_bus_message)

        # periodic maintenance
        # 일정간격 cleanup 실행 
        # 여기서 콜백이 True 반환해야 계속 반복됨 cleanup.py 참고
        GLib.timeout_add_seconds(self.cfg.retention_check_interval_sec, lambda: enforce_retention(self.cfg, self.repo))
        GLib.timeout_add_seconds(self.cfg.disk_check_interval_sec, lambda: enforce_disk_safety(self.cfg, self.repo))
        
        # 시작하자마자 1번 점검하고 가기
        enforce_retention(self.cfg, self.repo)
        enforce_disk_safety(self.cfg, self.repo)

        # 여기서 실제 녹화시작되는 부분
        # 여기서 실패시 카메라 미인식, caps 협상 실패, 플러그인 누락 같은 문제 가능성 크다.
        ret = self.pipeline.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            self.log.error("Failed to set pipeline to PLAYING")
            self.stop()
            return

        # Ctrl C , systemd stop 같은 종료 시그널 받으면 self.stop()호출
        # 파일 깨짐 방지 + 정상 종료
        def _sig_handler(signum, frame):
            self.log.info("Signal %s received; stopping", signum)
            self.stop()

        signal.signal(signal.SIGINT, _sig_handler)
        signal.signal(signal.SIGTERM, _sig_handler)

        self.log.info("Recording started")
        try:
            # 녹화는 계속 되긴함, bus message도 이 루프에서 처리
            self.loop.run()
        finally:
            # 어떤 이유든 루프 끝나면 자원 정리
            self.finalize()

    # 안전 종료를 위한 함수
    def stop(self) -> None:
        # stop 여러번 불려도 한 번만 수행 되도록 
        if self._stopping:
            return
        self._stopping = True
        try:
            # eos 보내기, 지금 까지 받은 데이터 마무리 하고 정상 종료
            # mp4mux/splitmuxsink가 컨테이너를 정상적으로 닫도록 유도해서 파일 손상 방지.
            if self.pipeline:
                self.pipeline.send_event(Gst.Event.new_eos())
        except Exception:
            pass
        # try:
        #     if self.loop and self.loop.is_running():
        #         self.loop.quit()
        # except Exception:
        #     pass
    
    # 자원 정리
    def finalize(self) -> None:
        try:
            if self.pipeline:
                # 파이프라인 리소스 해제
                self.pipeline.set_state(Gst.State.NULL)
        except Exception:
            pass
        try:
            # sqlite 연결 종료
            self.repo.conn.close()
        except Exception:
            pass
        self.log.info("Stopped")
