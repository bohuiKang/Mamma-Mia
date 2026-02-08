from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional
import json

# FL 기준: edge. 없이 import (edge를 PYTHONPATH에 올려서 hw_ai로 쓰는 방식)
from hw_ai.upload.queue.uploader_http import HttpUploader, HttpUploaderConfig


def upload_latest_event_immediate(
    *,
    event_root: str,
    endpoint: str,
    token: str,
    headers: Optional[Dict[str, str]] = None,
    complete: Optional[bool] = True,
) -> Dict[str, Any]:
    """
    Upload the latest event directory under event_root immediately (no queue).
    Reuses HttpUploader.upload_event_dir(event_dir).
    """
    root = Path(event_root)
    if not root.exists():
        return {"ok": False, "type": "unknown", "msg": f"event_root not found: {event_root}"}

    dirs = [p for p in root.iterdir() if p.is_dir()]
    if not dirs:
        return {"ok": False, "type": "unknown", "msg": f"no event dirs under: {event_root}"}

    job_dir = max(dirs, key=lambda p: p.stat().st_mtime)
    cfg = HttpUploaderConfig(endpoint=endpoint, token=token)
    uploader = HttpUploader(cfg=cfg)

    # NOTE: uploader_http.py가 extra headers를 지원하지 않으면 headers는 무시됨.
    # 필요하면 uploader_http.py에 extra_headers 병합 기능을 추가해야 함.
    r = uploader.upload_event_dir(job_dir, complete=complete)

    # UploadResult가 dataclass가 아닐 수도 있으니 안전하게 dict 변환
    try:
        payload = asdict(r)  # dataclass case
    except Exception:
        payload = dict(r.__dict__) if hasattr(r, "__dict__") else {"ok": bool(getattr(r, "ok", False))}

    if getattr(r, "ok", False):
        try:
            import shutil
            shutil.rmtree(job_dir)
            print(f"[direct_upload] cleanup ok: {job_dir}")
        except Exception as e:
            print(f"[direct_upload] cleanup failed: {job_dir} err={e}")

    payload["event_dir"] = str(job_dir)
    payload["ok"] = bool(payload.get("ok"))
    return payload
