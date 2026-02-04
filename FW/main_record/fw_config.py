from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    # Camera
    device: str = "/dev/video0" # USB 웹캠(V4L2) 장치 경로
    cctv_id: str = "cam01" # 카메라 식별자 
    root_dir: str = "/mnt/cctv/cam01" # 저장 루트 디렉토리

        # 해상도 
    width: int = 1280 # 가로 픽셀수
    height: int = 720 # 세로 픽셀수
    source_native_fps: int = 15 # 초당 프레임 수
    raw_fps: int = 10 # raw(YUYV) fallback 저장 목표

    # Recording
    segment_seconds: int = 10 # 분할 길이 10초
    retention_days: int = 7 # 7일 지나면 세그먼트 삭제

    # Disk safety
    min_free_percent: float = 10.0 # 10% 아래로 내려가면 오래된 영상 삭제
    min_free_gb: float = 5.0 # 디스크 여유 공간 최소 5GB

    # GStreamer mode
    # auto|h264|mjpeg|raw
    mode: str = "auto" # 지금은 auto 모드인데 jetson에서는 mjpeg로 돌아가는 것 확인함

    # Encoding (software default)
    bitrate_kbps: int = 1500 # 1500kbps = 1.5Mbps 낮추면 인코딩 부하 줄이기 가능

    # Maintenance timers
    retention_check_interval_sec: int = 600 # 보관 기간 삭제 체크 현재 600초 -test는 600초로 가고, 실제에서는 하루나 6시간 마다로 체크할것
    disk_check_interval_sec: int = 60 # 여유공간 체크 60초(1분)마다 
