from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from hw_ai.upload.queue.uploader_http import HttpUploader, HttpUploaderConfig


def _pick_latest_event_dir(event_root: Path) -> Path:
    candidates = [p.parent for p in event_root.rglob("meta.json")]
    if not candidates:
        raise RuntimeError(f"No event dirs with meta.json under: {event_root}")
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def _find_first_existing(parent: Path, names: list[str]) -> Optional[Path]:
    for n in names:
        p = parent / n
        if p.exists():
            return p
    return None


def upload_latest_event_immediate(
    *,
    event_root: str | os.PathLike,
    endpoint: str,
    token: str,
) -> dict:
    """
    큐 운영 없이: 가장 최근 이벤트 1개를 찾아 즉시 HTTP 업로드.
    (HttpUploader.upload_event_dir 재사용)
    """
    event_root_p = Path(event_root).resolve()
    event_dir = _pick_latest_event_dir(event_root_p)

    meta = event_dir / "meta.json"
    clip = event_dir / "clip.mp4"
    thumb = _find_first_existing(
        event_dir,
        ["thumb.jpg", "thumb.jpeg", "thumb.png", "thumbnail.jpg", "thumbnail.png"],
    )

    if not meta.exists():
        return {"ok": False, "event_dir": str(event_dir), "detail": "meta.json missing"}

    with tempfile.TemporaryDirectory(prefix="upload_job_") as td:
        job_dir = Path(td)
        shutil.copy2(meta, job_dir / "meta.json")
        if clip.exists():
            shutil.copy2(clip, job_dir / "clip.mp4")
        if thumb:
            shutil.copy2(thumb, job_dir / thumb.name)

        uploader = HttpUploader(HttpUploaderConfig(endpoint=endpoint, token=token))
        try:
            r = uploader.upload_event_dir(str(job_dir), attempts_so_far=0)
            return {"ok": bool(r), "event_dir": str(event_dir), "detail": "called upload_event_dir()"}
        except Exception as e:
            return {"ok": False, "event_dir": str(event_dir), "detail": f"upload_event_dir() error: {e!r}"}
