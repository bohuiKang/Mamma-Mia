from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from datetime import datetime, timezone, timedelta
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


# ------------------------------------------------------------
# TIMEDBG: verify what timestamp fields we are actually sending
# (prints only; does not change upload behavior)
# ------------------------------------------------------------
_KST = timezone(timedelta(hours=9))


def _classify_epoch(v: Any) -> str:
    try:
        iv = int(v)
    except Exception:
        return "non-int"
    n = len(str(abs(iv)))
    if n >= 13:
        return "ms"
    if n == 10:
        return "sec"
    return f"len={n}"


def _to_kst_str(v: Any) -> str:
    try:
        iv = int(v)
    except Exception:
        return "n/a"

    kind = _classify_epoch(iv)
    try:
        if kind == "ms":
            dt = datetime.fromtimestamp(iv / 1000.0, tz=_KST)
        elif kind == "sec":
            dt = datetime.fromtimestamp(iv, tz=_KST)
        else:
            return "n/a"
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return "n/a"


def _dump_time_fields(tag: str, meta: Dict[str, Any]) -> None:
    keys = [
        # epoch timeline (expected)
        "start_ts_ms", "end_ts_ms",
        "event_start_ts_ms", "event_end_ts_ms",
        "ingest_ts_ms",
        # preserved "real ms" if producer workaround is on
        "start_ts_epoch_ms", "end_ts_epoch_ms",
        "event_start_ts_epoch_ms", "event_end_ts_epoch_ms",
        "ingest_ts_epoch_ms",
        # source timeline (NOT epoch) - if consumer treats these as epoch, it'll show 1970
        "clip_start_time", "clip_end_time",
        "source_window_start_msec", "source_window_end_msec",
        "source_window_start_pos_frames", "source_window_end_pos_frames",
    ]

    print(f"\n[UPLOAD/TIMEDBG] {tag}", flush=True)
    for k in keys:
        if k in meta:
            v = meta.get(k)
            print(f"  - {k}: {v} ({_classify_epoch(v)}) kst={_to_kst_str(v)}", flush=True)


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

    def upload_event_dir(self, event_dir: Path, complete: Optional[bool] = True) -> UploadResult:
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
            _dump_time_fields("raw_meta (from file)", raw_meta)

            # SSOT normalize (있으면 적용)
            try:
                from hw_ai.clip.clip_writer import normalize_meta_for_central  # type: ignore
                meta = normalize_meta_for_central(raw_meta)
            except Exception:
                meta = dict(raw_meta)

            _dump_time_fields("meta (after normalize_meta_for_central)", meta)

            # (현재 로직 유지) 중앙 기준 최소 필드 체크
            missing = [k for k in ("bbox", "edge_score", "complete") if k not in meta]
            if missing:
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
                return UploadResult(ok=False, error_type="unknown", error_message="Authorization token is empty")
            headers["Authorization"] = auth

            # legacy auth-key 필요하면 선택적으로
            if self.cfg.send_legacy_auth_keys and self.cfg.token:
                headers.setdefault("auth-key", self.cfg.token)
                headers.setdefault("auth_key", self.cfg.token)

            # ----------------------------
            # multipart body
            # ----------------------------
            meta["complete"] = complete
            meta_json_str = json.dumps(meta, ensure_ascii=False)

            # sanity: confirm what we're about to send (roundtrip)
            try:
                _dump_time_fields("meta_json_str (roundtrip just before send)", json.loads(meta_json_str))
            except Exception:
                pass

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
            return UploadResult(ok=False, error_type="network", error_message=str(e))
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"{type(e).__name__}: {e}")
