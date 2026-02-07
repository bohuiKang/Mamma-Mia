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
    안정적인 idempotency key (32 hex)
    - event_id 우선
    - 없으면 meta 전체를 정렬해서 해시
    """
    base = str(meta.get("event_id") or "")
    if not base:
        base = json.dumps(meta, sort_keys=True, ensure_ascii=False)
    return hashlib.md5(base.encode("utf-8"), usedforsecurity=False).hexdigest()


def _pick_thumb(event_dir: Path) -> Path:
    """
    thumb.jpg 고정 대신 여러 확장자 지원
    """
    for name in ("thumb.jpg", "thumb.jpeg", "thumb.png", "thumb.webp"):
        fp = event_dir / name
        if fp.exists():
            return fp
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
    # caller-provided headers (e.g., from edge_web)
    extra_headers: Optional[Dict[str, str]] = None
    # 혹시 서버가 legacy 키도 보던 시절 대비용(기본 False 유지)
    send_legacy_auth_keys: bool = False


class HttpUploader:
    def __init__(self, cfg: HttpUploaderConfig):
        self.cfg = cfg

    def upload_event_dir(self, event_dir: Path) -> UploadResult:
        try:
            event_dir = Path(event_dir)
            meta_fp = event_dir / "meta.json"
            clip_fp = event_dir / "clip.mp4"
            thumb_fp = _pick_thumb(event_dir)

            if not meta_fp.exists():
                print(f"[upload] skip event={event_dir.name} reason=meta.json missing")
                return UploadResult(ok=False, error_type="unknown", error_message="meta.json missing")
            if not clip_fp.exists():
                print(f"[upload] skip event={event_dir.name} reason=clip.mp4 missing")
                return UploadResult(ok=False, error_type="unknown", error_message="clip.mp4 missing")
            if not thumb_fp.exists():
                print(f"[upload] skip event={event_dir.name} reason=thumb image missing")
                return UploadResult(ok=False, error_type="unknown", error_message="thumb image missing")

            raw_meta: Dict[str, Any] = json.loads(meta_fp.read_text(encoding="utf-8"))

            # SSOT normalize (있으면 적용)
            try:
                from hw_ai.clip.clip_writer import normalize_meta_for_central  # type: ignore

                meta = normalize_meta_for_central(raw_meta)
            except Exception:
                meta = dict(raw_meta)

            # (현재 로직 유지) 중앙 기준 최소 필드 체크
            missing = [k for k in ("bbox", "edge_score", "complete") if k not in meta]
            if missing:
                print(f"[upload] skip event={event_dir.name} reason=missing_fields {missing}")
                return UploadResult(
                    ok=False,
                    error_type="unknown",
                    error_message=f"meta.json missing required fields for central: {missing}",
                )

            idem_key = _idempotency_key(meta)

            # ----------------------------
            # headers 구성 (여기가 핵심)
            # ----------------------------
            headers: Dict[str, str] = {
                "Idempotency-Key": idem_key,
            }

            # extra_headers 병합: Authorization은 절대 덮지 못하게 막음
            if self.cfg.extra_headers:
                for k, v in self.cfg.extra_headers.items():
                    if str(k).lower() == "authorization":
                        continue
                    headers[str(k)] = str(v)

            # Authorization은 cfg.token으로 "무조건" 고정 (Bearer 보장)
            auth = _normalize_bearer(self.cfg.token)
            if not auth:
                print(f"[upload] fail event={event_dir.name} reason=empty_token")
                return UploadResult(ok=False, error_type="unknown", error_message="Authorization token is empty")
            headers["Authorization"] = auth

            # legacy auth-key 필요하면 선택적으로
            if self.cfg.send_legacy_auth_keys and self.cfg.token:
                headers.setdefault("auth-key", self.cfg.token)
                headers.setdefault("auth_key", self.cfg.token)

            # ----------------------------
            # multipart body
            # ----------------------------
            meta_json_str = json.dumps(meta, ensure_ascii=False)
            data = {"meta_json": meta_json_str}

            # 전송 시도 로그(간략)
            print(
                f"[upload] POST endpoint={self.cfg.endpoint} event={event_dir.name} "
                f"idem={idem_key[:8]} meta=meta.json thumb={thumb_fp.name} clip=clip.mp4"
            )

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

            # 응답 로그(간략)
            body_preview = (r.text or "").replace("\n", " ")[:120]
            print(f"[upload] RESP status={r.status_code} body={body_preview}")

            if 200 <= r.status_code < 300:
                return UploadResult(ok=True, http_status=r.status_code)

            if 400 <= r.status_code < 500:
                return UploadResult(
                    ok=False,
                    http_status=r.status_code,
                    error_type="http_4xx",
                    error_message=r.text[:500],
                )

            if 500 <= r.status_code < 600:
                return UploadResult(
                    ok=False,
                    http_status=r.status_code,
                    error_type="http_5xx",
                    error_message=r.text[:500],
                )

            return UploadResult(
                ok=False,
                http_status=r.status_code,
                error_type="unknown",
                error_message=r.text[:500],
            )

        except requests.RequestException as e:
            print(f"[upload] ERR type=network msg={e}")
            return UploadResult(ok=False, error_type="network", error_message=str(e))
        except Exception as e:
            print(f"[upload] ERR type=unknown msg={type(e).__name__}: {e}")
            return UploadResult(ok=False, error_type="unknown", error_message=f"{type(e).__name__}: {e}")
