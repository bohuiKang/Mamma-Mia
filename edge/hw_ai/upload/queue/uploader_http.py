from __future__ import annotations

import hashlib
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


def _normalize_bearer(token: str) -> str:
    t = (token or "").strip()
    if not t:
        return ""
    return t if t.lower().startswith("bearer ") else f"Bearer {t}"


def _idempotency_key(meta: Dict[str, Any]) -> str:
    """
    안전한 길이/문자만 쓰는 idempotency key (고정 32 hex)
    - event_id 우선
    - 없으면 meta 전체를 정렬해서 해시
    """
    base = str(meta.get("event_id") or "")
    if not base:
        base = json.dumps(meta, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(base.encode("utf-8"), usedforsecurity=False).hexdigest()  # 32 chars


def _pick_thumb(event_dir: Path) -> Path:
    """
    thumb.jpg만 고정하면 현장에서 자주 깨짐.
    thumb.(jpg|jpeg|png|webp) 순서로 탐색.
    """
    for name in ("thumb.jpg", "thumb.jpeg", "thumb.png", "thumb.webp"):
        fp = event_dir / name
        if fp.exists():
            return fp
    # 기존 규칙 유지(에러 메시지 일관성)
    return event_dir / "thumb.jpg"


def _guess_thumb_mime(thumb_fp: Path) -> str:
    ext = thumb_fp.suffix.lower()
    if ext in [".jpg", ".jpeg"]:
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    return "application/octet-stream"


@dataclass
class HttpUploaderConfig:
    endpoint: str
    token: str
    timeout_sec: int = 30
    # caller-provided headers (e.g., Authorization from edge_web)
    extra_headers: Optional[Dict[str, str]] = None
    # 선택: auth-key류를 여전히 요구하는 서버가 있을 때만 True
    send_legacy_auth_keys: bool = False


class HttpUploader:
    def __init__(self, cfg: HttpUploaderConfig):
        self.cfg = cfg

    def upload_event_dir(self, event_dir: Path, *, attempts_so_far: int) -> UploadResult:
        _ = attempts_so_far
        try:
            event_dir = Path(event_dir)
            meta_fp = event_dir / "meta.json"
            clip_fp = event_dir / "clip.mp4"
            thumb_fp = _pick_thumb(event_dir)

            if not meta_fp.exists():
                return UploadResult(ok=False, error_type="unknown", error_message="meta.json missing")
            if not clip_fp.exists():
                return UploadResult(ok=False, error_type="unknown", error_message="clip.mp4 missing")
            if not thumb_fp.exists():
                return UploadResult(ok=False, error_type="unknown", error_message="thumb image missing")

            raw_meta: Dict[str, Any] = json.loads(meta_fp.read_text(encoding="utf-8"))

            # SSOT normalize (있으면 적용)
            try:
                from hw_ai.clip.clip_writer import normalize_meta_for_central  # type: ignore

                meta = normalize_meta_for_central(raw_meta)
            except Exception:
                meta = dict(raw_meta)

            # (너 흐름 유지) 중앙 기준 최소 필드 체크
            missing = [k for k in ("bbox", "edge_score", "complete") if k not in meta]
            if missing:
                return UploadResult(
                    ok=False,
                    error_type="unknown",
                    error_message=f"meta.json missing required fields for central: {missing}",
                )

            idem_key = _idempotency_key(meta)

            # headers: 기본은 Authorization만. (Bearer 보장)
            headers: Dict[str, str] = {
                "Idempotency-Key": idem_key,
            }

            # extra_headers가 있으면 caller가 최우선(override)
            if self.cfg.extra_headers:
                headers.update({str(k): str(v) for k, v in self.cfg.extra_headers.items()})

            # Authorization이 아직 없으면 token으로 채움
            if "Authorization" not in headers and self.cfg.token:
                headers["Authorization"] = _normalize_bearer(self.cfg.token)

            # legacy auth-key 필요하면 선택적으로
            if self.cfg.send_legacy_auth_keys and self.cfg.token:
                headers.setdefault("auth-key", self.cfg.token)
                headers.setdefault("auth_key", self.cfg.token)

            meta_json_str = json.dumps(meta, ensure_ascii=False)

            data = {"meta_json": meta_json_str}

            with thumb_fp.open("rb") as thumb_f, clip_fp.open("rb") as clip_f:
                files = {
                    "thumbnail_image": (thumb_fp.name, thumb_f, _guess_thumb_mime(thumb_fp)),
                    "clip_video": ("clip.mp4", clip_f, "video/mp4"),
                }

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
                return UploadResult(ok=False, http_status=r.status_code, error_type="http_4xx", error_message=r.text[:500])

            if 500 <= r.status_code < 600:
                return UploadResult(ok=False, http_status=r.status_code, error_type="http_5xx", error_message=r.text[:500])

            return UploadResult(ok=False, http_status=r.status_code, error_type="unknown", error_message=r.text[:500])

        except requests.RequestException as e:
            return UploadResult(ok=False, error_type="network", error_message=str(e))
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"{type(e).__name__}: {e}")
