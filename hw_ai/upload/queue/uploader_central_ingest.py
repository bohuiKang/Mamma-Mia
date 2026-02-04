from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import requests

from .uploader_mock import UploadResult


# Cloudflare retry 대상
RETRY_STATUS = {502, 503, 504, 524}

# Cloudflare 100MB strict → multipart 오버헤드 고려 마진
CF_STRICT_LIMIT = 100 * 1024 * 1024
CF_SAFE_LIMIT = 95 * 1024 * 1024


def _guess_thumb_mime(fp: Path) -> str:
    ext = fp.suffix.lower()
    if ext == ".png":
        return "image/png"
    return "image/jpeg"


@dataclass
class CentralIngestUploaderConfig:
    endpoint: str
    token: str
    timeout_sec: int = 60


def _build_idempotency_key(meta: Dict[str, Any]) -> str:
    cctv_id = str(meta.get("cctv_id", "") or "")
    search_id = str(meta.get("search_id", "") or "")
    event_id = str(meta.get("event_id", "") or "")
    return f"{cctv_id}:{search_id}:{event_id}"


class CentralIngestUploader:
    def __init__(self, cfg: CentralIngestUploaderConfig):
        self.cfg = cfg

    def upload_event_dir(self, event_dir: Path, *, attempts_so_far: int) -> UploadResult:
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

            clip_size = clip_fp.stat().st_size
            meta_size = meta_fp.stat().st_size
            thumb_size = thumb_fp.stat().st_size
            total_size = clip_size + meta_size + thumb_size

            if clip_size >= CF_SAFE_LIMIT:
                mb = clip_size / (1024 * 1024)
                return UploadResult(ok=False, error_type="unknown", error_message=f"clip too large (~{mb:.2f}MB)")

            if total_size >= CF_SAFE_LIMIT:
                mb = total_size / (1024 * 1024)
                return UploadResult(ok=False, error_type="unknown", error_message=f"request too large (~{mb:.2f}MB)")

            meta: Dict[str, Any] = json.loads(meta_fp.read_text(encoding="utf-8"))
            idem_key = _build_idempotency_key(meta)

            headers = {
                "Authorization": f"Bearer {self.cfg.token}",
                "Idempotency-Key": idem_key,
            }

            # meta는 문자열 필드
            data = {
                "meta_json": meta_fp.read_text(encoding="utf-8"),
            }

            # ��� 스트리밍 업로드: 파일 핸들 전달
            with thumb_fp.open("rb") as thumb_f, clip_fp.open("rb") as clip_f:
                files = {
                    "thumbnail_image": ("thumb.jpg", thumb_f, _guess_thumb_mime(thumb_fp)),
                    "clip_video": ("clip.mp4", clip_f, "video/mp4"),
                }

                return self._post_once(headers=headers, data=data, files=files)

        except requests.RequestException as e:
            return UploadResult(ok=False, error_type="network", error_message=str(e))
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"{type(e).__name__}: {e}")

    def _post_once(self, *, headers, data, files) -> UploadResult:
        try:
            r = requests.post(
                self.cfg.endpoint,
                headers=headers,
                data=data,
                files=files,
                timeout=self.cfg.timeout_sec,
            )

            if 200 <= r.status_code < 300:
                return UploadResult(ok=True, http_status=r.status_code)

            if 400 <= r.status_code < 500:
                return UploadResult(
                    ok=False,
                    http_status=r.status_code,
                    error_type="http_4xx",
                    error_message=r.text[:300],
                )

            if r.status_code in RETRY_STATUS or (500 <= r.status_code < 600):
                return UploadResult(
                    ok=False,
                    http_status=r.status_code,
                    error_type="http_5xx",
                    error_message=r.text[:300],
                )

            return UploadResult(
                ok=False,
                http_status=r.status_code,
                error_type="unknown",
                error_message=r.text[:300],
            )

        except requests.RequestException as e:
            return UploadResult(ok=False, error_type="network", error_message=str(e))
