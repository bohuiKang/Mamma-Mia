from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, Optional
import json
import time
import requests

from edge.hw_ai.upload.queue.types import UploadResult
from edge.hw_ai.upload.queue.io import UploadQueuePaths

# ✅ import 경로 통일 (기존: hw_ai.clip.clip_writer)
try:
    from edge.hw_ai.clip.clip_writer import normalize_meta_for_central
except Exception:  # fallback for FL/alt PYTHONPATH
    from hw_ai.clip.clip_writer import normalize_meta_for_central


class HttpUploader:
    def __init__(
        self,
        *,
        endpoint: str,
        token: Optional[str] = None,
        timeout_sec: float = 30.0,
    ):
        self.endpoint = endpoint
        self.token = token
        self.timeout_sec = float(timeout_sec)

    def upload_event_dir(self, event_dir: Path) -> UploadResult:
        meta_fp = event_dir / "meta.json"
        clip_fp = event_dir / "clip.mp4"

        if not meta_fp.exists():
            return UploadResult(ok=False, error_type="unknown", error_message="meta.json missing")
        if not clip_fp.exists():
            return UploadResult(ok=False, error_type="unknown", error_message="clip.mp4 missing")

        try:
            meta = json.loads(meta_fp.read_text(encoding="utf-8"))
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"meta.json read failed: {e}")

        # clip_writer 기준 SSOT 정규화
        try:
            meta = normalize_meta_for_central(meta)
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"meta normalize failed: {e}")

        headers: Dict[str, str] = {}
        if self.token:
            headers["Authorization"] = self.token

        try:
            with open(clip_fp, "rb") as clip_f:
                files = {
                    "meta_json": ("meta.json", json.dumps(meta), "application/json"),
                    "clip_video": ("clip.mp4", clip_f, "video/mp4"),
                }
                resp = requests.post(
                    self.endpoint,
                    files=files,
                    headers=headers,
                    timeout=self.timeout_sec,
                )
        except Exception as e:
            return UploadResult(ok=False, error_type="network", error_message=str(e))

        if not resp.ok:
            return UploadResult(
                ok=False,
                error_type="http_4xx" if 400 <= resp.status_code < 500 else "http_5xx",
                error_message=resp.text,
            )

        return UploadResult(ok=True)
