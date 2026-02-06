from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import requests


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
    t = (token or "").strip()
    if not t:
        return ""
    if t.lower().startswith("bearer "):
        return t
    return f"Bearer {t}"


@dataclass(frozen=True)
class HttpDirectUploader:
    endpoint: str
    token: Optional[str] = None
    timeout_sec: float = 30.0

    def upload(
        self,
        *,
        meta_fp: Path,
        clip_fp: Path,
        thumb_fp: Path,
    ) -> Tuple[bool, int, str]:
        # meta.json -> dict
        meta = json.loads(meta_fp.read_text(encoding="utf-8"))

        headers: Dict[str, str] = {}
        if self.token:
            headers["Authorization"] = _normalize_auth_token(self.token)

        data = {"meta_json": json.dumps(meta, ensure_ascii=False)}

        with open(thumb_fp, "rb") as thumb_f, open(clip_fp, "rb") as clip_f:
            files = {
                "thumbnail_image": ("thumb" + thumb_fp.suffix.lower(), thumb_f, _guess_thumb_mime(thumb_fp)),
                "clip_video": ("clip.mp4", clip_f, "video/mp4"),
            }
            r = requests.post(self.endpoint, headers=headers, data=data, files=files, timeout=self.timeout_sec)

        return (r.ok, r.status_code, r.text)
