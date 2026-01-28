from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class UploadResult:
    ok: bool
    http_status: Optional[int] = None
    error_type: Optional[str] = None   # "network" | "http_5xx" | "http_4xx" | "unknown"
    error_message: Optional[str] = None


class MockUploader:
    """
    mode:
      - "success": always success
      - "flaky": fail `fail_times` times as network error based on attempts, then success
      - "http4xx": always 400
      - "http5xx": always 503
    """
    def __init__(self, mode: str = "success", fail_times: int = 0):
        self.mode = mode
        self.fail_times = max(0, int(fail_times))

    def upload_event_dir(self, event_dir: Path, *, attempts_so_far: int) -> UploadResult:
        # attempts_so_far: number of failures already recorded before this try
        if self.mode == "success":
            return UploadResult(ok=True, http_status=200)

        if self.mode == "flaky":
            # fail first N tries
            if attempts_so_far < self.fail_times:
                return UploadResult(ok=False, error_type="network", error_message="simulated network failure")
            return UploadResult(ok=True, http_status=200)

        if self.mode == "http4xx":
            return UploadResult(ok=False, http_status=400, error_type="http_4xx", error_message="simulated 400")

        if self.mode == "http5xx":
            return UploadResult(ok=False, http_status=503, error_type="http_5xx", error_message="simulated 503")

        return UploadResult(ok=False, error_type="unknown", error_message=f"unknown mode: {self.mode}")
