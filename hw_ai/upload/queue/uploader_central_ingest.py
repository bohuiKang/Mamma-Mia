from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import requests

from .uploader_mock import UploadResult


# Cloudflare: 524 (timeout)도 재시도 대상으로 취급
RETRY_STATUS = {502, 503, 504, 524}

def _guess_thumb_mime(fp: Path) -> str:
    ext = fp.suffix.lower()
    if ext == ".png":
        return "image/png"
    return "image/jpeg"



@dataclass
class CentralIngestUploaderConfig:
    endpoint: str  # e.g. https://api.yourdomain.com/api/v1/ingest
    token: str     # Bearer <token> (token string only; we'll attach "Bearer")
    timeout_sec: int = 60
    max_retries: int = 5
    backoff_base_sec: float = 1.0  # 1,2,4,8...


def _build_idempotency_key(meta: Dict[str, Any]) -> str:
    # 조합(임시): cctv_id + search_id + event_id
    # (서버는 search_id 기준으로 ignore 한다고 했지만, 헤더 키로도 안정성 확보)
    cctv_id = str(meta.get("cctv_id", "") or "")
    search_id = str(meta.get("search_id", "") or "")
    event_id = str(meta.get("event_id", "") or "")
    return f"{cctv_id}:{search_id}:{event_id}"


class CentralIngestUploader:
    def __init__(self, cfg: CentralIngestUploaderConfig):
        self.cfg = cfg

    def upload_event_dir(self, event_dir: Path, *, attempts_so_far: int) -> UploadResult:
        # attempts_so_far: state_machine에서 넘겨주면 backoff에 활용 가능
        try:
            event_dir = Path(event_dir)
            meta_fp = event_dir / "meta.json"
            clip_fp = event_dir / "clip.mp4"
            thumb_fp = event_dir / "thumb.jpg"

            if not meta_fp.exists():
                return UploadResult(ok=False, error_type="unknown", error_message="meta.json missing")
            if not clip_fp.exists():
                return UploadResult(ok=False, error_type="unknown", error_message="clip.mp4 missing")
            if not thumb_fp.exists():
                return UploadResult(ok=False, error_type="unknown", error_message="thumb.jpg missing")

            # Cloudflare request size: 100MB strict
            clip_size = clip_fp.stat().st_size
            if clip_size >= 100 * 1024 * 1024:
                mb = clip_size / (1024 * 1024)
                return UploadResult(ok=False, error_type="unknown", error_message=f"clip too large (>=100MB): {mb:.2f}MB")

            # Cloudflare request size: 100MB strict (total request size)
            meta_size = meta_fp.stat().st_size
            thumb_size = thumb_fp.stat().st_size
            total_size = meta_size + thumb_size + clip_size
            if total_size >= 100 * 1024 * 1024:
                mb = total_size / (1024 * 1024)
                return UploadResult(ok=False, error_type="unknown", error_message=f"request too large (>=100MB): {mb:.2f}MB")
            # Cloudflare request size: 100MB strict (request total can exceed)

            meta: Dict[str, Any] = json.loads(meta_fp.read_text(encoding="utf-8"))
            idem_key = _build_idempotency_key(meta)

            headers = {
                "Authorization": f"Bearer {self.cfg.token}",
                "Idempotency-Key": idem_key,
            }

            # 중앙 ingest 규격:
            # - metadata: String(JSON)
            # - thumbnail: File(jpg/png)
            # - clip: File(mp4)
            data = {
                "meta_json": meta_fp.read_text(encoding="utf-8"),
            }
            files = {
                "thumbnail_image": ("thumb.jpg", thumb_fp.read_bytes(), _guess_thumb_mime(thumb_fp)),
                "clip_video": ("clip.mp4", clip_fp.read_bytes(), "video/mp4"),
            }

            return self._post_with_retry(headers=headers, data=data, files=files)

        except requests.RequestException as e:
            return UploadResult(ok=False, error_type="network", error_message=str(e))
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"{type(e).__name__}: {e}")

    def _post_with_retry(self, *, headers, data, files) -> UploadResult:
        attempt = 0
        last_resp = None

        while True:
            try:
                r = requests.post(
                    self.cfg.endpoint,
                    headers=headers,
                    data=data,
                    files=files,
                    timeout=self.cfg.timeout_sec,
                )
                last_resp = r

                if 200 <= r.status_code < 300:
                    return UploadResult(ok=True, http_status=r.status_code)

                if 400 <= r.status_code < 500:
                    # non-retryable
                    return UploadResult(ok=False, http_status=r.status_code, error_type="http_4xx", error_message=r.text[:300])

                if r.status_code in RETRY_STATUS or (500 <= r.status_code < 600):
                    attempt += 1
                    if attempt > self.cfg.max_retries:
                        return UploadResult(ok=False, http_status=r.status_code, error_type="http_5xx", error_message=r.text[:300])

                    # exponential backoff: 1,2,4,8...
                    sleep_sec = self.cfg.backoff_base_sec * (2 ** (attempt - 1))
                    time.sleep(sleep_sec)
                    continue

                return UploadResult(ok=False, http_status=r.status_code, error_type="unknown", error_message=r.text[:300])

            except requests.RequestException as e:
                attempt += 1
                if attempt > self.cfg.max_retries:
                    return UploadResult(ok=False, error_type="network", error_message=str(e))

                sleep_sec = self.cfg.backoff_base_sec * (2 ** (attempt - 1))
                time.sleep(sleep_sec)
                continue
