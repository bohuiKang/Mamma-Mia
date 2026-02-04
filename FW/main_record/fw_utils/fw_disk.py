from __future__ import annotations
import shutil
from dataclasses import dataclass

@dataclass(frozen=True)
class DiskStats:
    free_percent: float
    free_gb: float

def disk_free_stats(path: str) -> DiskStats:
    usage = shutil.disk_usage(path)
    free_percent = (usage.free / usage.total * 100.0) if usage.total else 0.0
    free_gb = usage.free / (1024 ** 3)
    return DiskStats(free_percent=free_percent, free_gb=free_gb)
