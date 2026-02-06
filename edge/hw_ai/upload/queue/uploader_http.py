from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import requests


@dataclass
class UploadResult:
    ok: bool
    http_status: Optional[int] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None


def _build_event_uid(meta: Dict[str, Any]) -> str:
    """
    Build idempotency key from meta.
    Must be stable for the same event.
    """
    # 기본은 event_id, 없으면 fallback
    if "event_id" in meta:
        return str(meta["event_id"])
    return json.dumps(meta, sort_keys=True)[:64]


@dataclass
class HttpUploaderConfig:
    endpoint: str
    token: str
    timeout_sec: int = 30
    # NEW: caller-provided headers (e.g., Authorization from edge_web task)
    extra_headers: Optional[Dict[str, str]] = None


class HttpUploader:
    def __init__(self, cfg: HttpUploaderConfig):
        self.cfg = cfg

    def upload_event_dir(self, event_dir: Path, *, attempts_so_far: int) -> UploadResult:
        try:
            _ = attempts_so_far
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

            # -------------------------------------------------
            # Load meta.json and normalize to SSOT (central)
            # -------------------------------------------------
            raw_meta: Dict[str, Any] = json.loads(meta_fp.read_text(encoding="utf-8"))

            try:
                # clip_writer 기준 SSOT 정규화
                from hw_ai.clip.clip_writer import normalize_meta_for_central
                meta = normalize_meta_for_central(raw_meta)
            except Exception:
                # fallback: 그래도 검증은 수행
                meta = dict(raw_meta)

            # Required fields check
            missing = [k for k in ("bbox", "edge_score", "complete") if k not in meta]
            if missing:
                return UploadResult(
                    ok=False,
                    error_type="unknown",
                    error_message=f"meta.json missing required fields for central: {missing}",
                )

            # Idempotency key (normalized meta 기준)
            idem_key = _build_event_uid(meta)

            # Base headers (token-based)
            headers: Dict[str, str] = {
                "Authorization": self.cfg.token,
                "auth-key": self.cfg.token,
                "auth_key": self.cfg.token,
                "Idempotency-Key": idem_key,
            }
            # NEW: merge caller headers (caller wins -> can override Authorization)
            if self.cfg.extra_headers:
                headers.update({str(k): str(v) for k, v in self.cfg.extra_headers.items()})

            meta_json_str = json.dumps(meta, ensure_ascii=False)

            # Debug log (핵심만)
            print(
                f"[upload] event_dir={event_dir.name} "
                f"bbox={meta.get('bbox')} "
                f"edge_score={meta.get('edge_score')} "
                f"complete={meta.get('complete')}"
            )

            data = {"meta_json": meta_json_str}
            print(thumb_fp)
            with thumb_fp.open("rb") as thumb_f, clip_fp.open("rb") as clip_f:
                files = {
                    "thumbnail_image": ("thumb.jpg", thumb_f, "image/jpeg"),
                    "clip_video": ("clip.mp4", clip_f, "video/mp4"),
                }

                r = requests.post(
                    self.cfg.endpoint,
                    headers=headers,
                    data=data,
                    files=files,
                    timeout=self.cfg.timeout_sec,
                )

                print(r.status_code)
                print(r.text)

            if 200 <= r.status_code < 300:
                return UploadResult(ok=True, http_status=r.status_code)

            if 400 <= r.status_code < 500:
                return UploadResult(
                    ok=False,
                    http_status=r.status_code,
                    error_type="http_4xx",
                    error_message=r.text[:300],
                )

            if 500 <= r.status_code < 600:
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
        except Exception as e:
            return UploadResult(
                ok=False,
                error_type="unknown",
                error_message=f"{type(e).__name__}: {e}",
            )
