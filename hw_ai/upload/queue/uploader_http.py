from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import requests

from .uploader_mock import UploadResult


@dataclass
class HttpUploaderConfig:
    endpoint: str  # e.g. http://central-host/api/v1/events/upload
    token: str     # Bearer <token>
    timeout_sec: int = 30


def _build_event_uid(meta: Dict[str, Any]) -> str:
    camera_id = str(meta.get("camera_id", "") or "")
    event_id = str(meta.get("event_id", "") or "")
    return f"{camera_id}:{event_id}"


class HttpUploader:
    def __init__(self, cfg: HttpUploaderConfig):
        self.cfg = cfg

    def upload_event_dir(self, event_dir: Path, *, attempts_so_far: int) -> UploadResult:
        # attempts_so_far is kept for interface parity (can be used for backoff/logging)
        try:
            event_dir = Path(event_dir)
            meta_fp = event_dir / "meta.json"
            clip_fp = event_dir / "clip.mp4"
            thumb_fp = event_dir / "thumb.jpg"

            if not meta_fp.exists():
                return UploadResult(ok=False, error_type="unknown", error_message="meta.json missing")

            meta = json.loads(meta_fp.read_text(encoding="utf-8"))
            event_uid = _build_event_uid(meta)

            headers = {
                "Authorization": f"Bearer {self.cfg.token}",
                "Idempotency-Key": event_uid,
            }

            prio = int(meta.get("priority", 1) or 1)

            # multipart: meta(required), video(optional by policy), image(optional)
            files = {
                "meta": ("meta.json", meta_fp.read_bytes(), "application/json"),
            }

            if prio == 2:
                if not clip_fp.exists():
                    return UploadResult(ok=False, error_type="unknown", error_message="clip.mp4 missing (priority=2)")
                files["video"] = ("clip.mp4", clip_fp.read_bytes(), "video/mp4")
            else:
                # priority=1: thumb-only allowed, but if clip exists we can still attach
                if clip_fp.exists():
                    files["video"] = ("clip.mp4", clip_fp.read_bytes(), "video/mp4")

            if thumb_fp.exists():
                files["image"] = ("thumb.jpg", thumb_fp.read_bytes(), "image/jpeg")

            r = requests.post(self.cfg.endpoint, headers=headers, files=files, timeout=self.cfg.timeout_sec)

            if 200 <= r.status_code < 300:
                return UploadResult(ok=True, http_status=r.status_code)

            if 400 <= r.status_code < 500:
                return UploadResult(ok=False, http_status=r.status_code, error_type="http_4xx", error_message=r.text[:300])

            if 500 <= r.status_code < 600:
                return UploadResult(ok=False, http_status=r.status_code, error_type="http_5xx", error_message=r.text[:300])

            return UploadResult(ok=False, http_status=r.status_code, error_type="unknown", error_message=r.text[:300])

        except requests.RequestException as e:
            return UploadResult(ok=False, error_type="network", error_message=str(e))
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"{type(e).__name__}: {e}")
