from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional

from hw_ai.upload.queue.uploader_http import HttpUploader, HttpUploaderConfig


def upload_latest_event_immediate(
    *,
    event_root: str,
    endpoint: str,
    token: str,
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """
    Upload the latest event directory under event_root immediately (no queue).
    (HttpUploader.upload_event_dir 재사용)
    """
    root = Path(event_root)
    if not root.exists():
        return {"ok": False, "type": "unknown", "msg": f"event_root not found: {event_root}"}

    # latest event dir: use mtime
    dirs = [p for p in root.iterdir() if p.is_dir()]
    if not dirs:
        return {"ok": False, "type": "unknown", "msg": f"no event dirs under: {event_root}"}

    job_dir = max(dirs, key=lambda p: p.stat().st_mtime)

    uploader = HttpUploader(
        HttpUploaderConfig(
            endpoint=endpoint,
            token=token,
            extra_headers=headers,
        )
    )

    r = uploader.upload_event_dir(job_dir, attempts_so_far=0)

    if r.ok:
        try:
            import shutil
            shutil.rmtree(job_dir)
            print(f"[direct_upload] cleanup ok: {job_dir}")
        except Exception as e:
            print(f"[direct_upload] cleanup failed: {job_dir} err={e}")

    payload = asdict(r)
    payload["event_dir"] = str(job_dir)
    payload["ok"] = bool(payload.get("ok"))
    return payload
