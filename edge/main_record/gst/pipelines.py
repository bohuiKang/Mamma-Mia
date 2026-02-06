from __future__ import annotations
import subprocess
# 외부 커맨드 실행을 위해 subprocess import 
from typing import Literal
from fw_config import Config

Mode = Literal["auto", "h264", "mjpeg", "raw"]
# 4개중 하나만 허용 

# device는 비디오 장치 경로
def detect_mode_v4l2(device: str) -> Mode:
    """Best-effort detection of camera output format via v4l2-ctl."""
    try:
        # Jetson에서 v412-ctl이 표준 도구라서 지원 포맷 조회 - v412-ctl 실행기 역할
        # 터미널 명령어를 실행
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

# mode 확정 auto -> 확정 모드로 
def resolve_mode(cfg: Config) -> Mode:
    if cfg.mode == "auto":
        return detect_mode_v4l2(cfg.device)
    return cfg.mode


def build_record_pipeline(cfg: Config, *, session_dir: str, mode: str | None = None) -> str:
    """Return a GStreamer pipeline string for segmented MP4 recording.

    Notes:
    - This is the *software encoding* default (x264enc).
    - For Jetson HW encoding, later swap encoder block (nvv4l2h264enc) here.
    -> 근데 nvv4l2h264enc 이 없던걸로 기억하는데
    """
    mode = resolve_mode(cfg) if mode is None else mode

    max_size_time_ns = cfg.segment_seconds * 1_000_000_000 # splitmuxsink가 시간을 나노초(ns)로 받음
    fallback_location = f"{session_dir}/seg_%05d.mp4" 

    # splitmuxsink expects encoded elementary stream that muxer can accept.
    # We'll produce H.264 into mp4mux.
    # H.264 스트림을 정리 → MP4로 포장 → 10초(또는 설정값)마다 파일로 쪼개 저장
    sink = (
        "h264parse config-interval=1 ! "
        "video/x-h264,stream-format=avc,alignment=au ! "
        f"splitmuxsink name=smux muxer-factory=mp4mux "
        f"max-size-time={max_size_time_ns} "
        "max-size-bytes=0 send-keyframe-requests=true "
        f'location="{fallback_location}"'
    )

    target_fps = cfg.raw_fps if mode == "raw" else cfg.source_native_fps

    enc_x264 = (
        f"x264enc tune=zerolatency speed-preset=superfast bitrate={cfg.bitrate_kbps} "
        f"key-int-max={target_fps*2} bframes=0 ! "
    )

    # If webcam runs at 30fps, normalize down to cfg.source_native_fps via videorate.
    force_fps = f"videorate ! video/x-raw,framerate={target_fps}/1"

    if mode == "mjpeg":
        return (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"image/jpeg,width={cfg.width},height={cfg.height} ! "
            "jpegdec ! videoconvert ! "
            f"{force_fps} ! "
            f"{enc_x264}"
            f"{sink}"
        )

    if mode == "h264":
        # Current safe path: decode -> re-encode (compatible, but wastes CPU).
        # Later you can add a *passthrough* variant: v4l2src ! video/x-h264 ! h264parse ! splitmuxsink.
        return (
            f"v4l2src device={cfg.device} do-timestamp=true ! "
            f"video/x-h264,width={cfg.width},height={cfg.height} ! "
            "h264parse ! avdec_h264 ! videoconvert ! "
            f"{force_fps} ! "
            f"{enc_x264}"
            f"{sink}"
        )

    # raw
    return (
        f"v4l2src device={cfg.device} do-timestamp=true ! "
        f"video/x-raw,width={cfg.width},height={cfg.height} ! "
        "videoconvert ! "
        f"{force_fps} ! "
        f"{enc_x264}"
        f"{sink}"
    )
