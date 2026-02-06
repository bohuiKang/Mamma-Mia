from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    # Camera (Windows: FFmpeg dshow device name)
    device: str = "Camera Sensor OV02C10"
    cctv_id: str = "cctv03"
    root_dir: str = "./cctv_data/cctv03"

    width: int = 1280
    height: int = 720
    source_native_fps: int = 15
    raw_fps: int = 10

    # Recording
    segment_seconds: int = 10
    retention_days: int = 7

    # Disk safety
    min_free_percent: float = 10.0
    min_free_gb: float = 5.0

    # Mode (kept for DB compatibility)
    mode: str = "ffmpeg_dshow"

    # Encoding
    bitrate_kbps: int = 1500

    # Maintenance timers (polling loop uses these)
    retention_check_interval_sec: int = 600
    disk_check_interval_sec: int = 60

    # Windows-only: how often to scan for new segment files
    scan_interval_sec: float = 0.5
    # consider file "closed" if size is unchanged for this many consecutive scans
    stable_scans: int = 4
