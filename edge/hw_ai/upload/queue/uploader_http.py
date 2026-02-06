from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import requests

from .result import UploadResult
from .normalize_meta import normalize_meta_for_central


def _guess_thumb_mime(thumb_fp: Path) -> str:
    ext = thumb_fp.suffix.lower()
    if ext in [".jpg", ".jpeg"]:
        return "image/jpeg"
    if ext == ".png":
        return "image/png"
    if ext == ".webp":
        return "image/webp"
    return "application/octet-stream"


def _normalize_auth_token(token: str) -> str:
    """
    서버가 보통 'Authorization: Bearer <token>' 형태를 기대하므로
    - 이미 Bearer가 있으면 그대로
    - 없으면 붙여서 보냄
    """
    t = (token or "").strip()
    if not t:
        return ""
    if t.lower().startswith("bearer "):
        return t
    return f"Bearer {t}"


@dataclass(frozen=True)
class HttpUploader:
    endpoint: str
    token: Optional[str] = None
    timeout_sec: float = 30.0

    def upload_one(self, *, event_dir: Path, meta_fp: Path, clip_fp: Path, thumb_fp: Optional[Path]) -> UploadResult:
        # 1) meta.json 읽기
        try:
            meta = json.loads(meta_fp.read_text(encoding="utf-8"))
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"meta.json read failed: {e}")

        # 2) SSOT 정규화
        try:
            meta = normalize_meta_for_central(meta)
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"meta normalize failed: {e}")

        # 3) 헤더 (Authorization)
        headers: Dict[str, str] = {}
        if self.token:
            auth = _normalize_auth_token(self.token)
            if auth:
                headers["Authorization"] = auth

        # 4) multipart 구성
        #    - meta_json: "문자열" form field (data)
        #    - thumbnail_image / clip_video: 파일 (files)
        data = {
            "meta_json": json.dumps(meta, ensure_ascii=False),
        }

        files = {}

        # thumbnail_image는 서버에서 필수라고 했으니:
        # thumb_fp가 없으면 여기서 명확히 실패 처리 (조용히 보내면 서버가 422로 터짐)
        if not thumb_fp:
            return UploadResult(ok=False, error_type="unknown", error_message="thumbnail_image missing: thumb_fp is None")

        try:
            thumb_f = open(thumb_fp, "rb")
        except Exception as e:
            return UploadResult(ok=False, error_type="unknown", error_message=f"thumbnail open failed: {e}")

        try:
            # clip_video
            clip_f = open(clip_fp, "rb")
        except Exception as e:
            thumb_f.close()
            return UploadResult(ok=False, error_type="unknown", error_message=f"clip open failed: {e}")

        try:
            files["thumbnail_image"] = ("thumb" + thumb_fp.suffix.lower(), thumb_f, _guess_thumb_mime(thumb_fp))
            files["clip_video"] = ("clip.mp4", clip_f, "video/mp4")

            resp = requests.post(
                self.endpoint,
                headers=headers,
                data=data,
                files=files,
                timeout=self.timeout_sec,
            )
        except Exception as e:
            return UploadResult(ok=False, error_type="network", error_message=str(e))
        finally:
            try:
                thumb_f.close()
            except Exception:
                pass
            try:
                clip_f.close()
            except Exception:
                pass

        if not resp.ok:
            return UploadResult(
                ok=False,
                error_type="http_4xx" if 400 <= resp.status_code < 500 else "http_5xx",
                error_message=resp.text,
            )

        return UploadResult(ok=True)
