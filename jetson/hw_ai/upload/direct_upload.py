from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional
import json

from datetime import datetime, timezone, timedelta

# FL 기준: edge. 없이 import (edge를 PYTHONPATH에 올려서 hw_ai로 쓰는 방식)
from hw_ai.upload.queue.uploader_http import HttpUploader, HttpUploaderConfig


# --------------------------
# TIMEDBG helpers (prints)
# --------------------------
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
        # preserved "real ms" (workaround)
        "start_ts_epoch_ms", "end_ts_epoch_ms",
        "event_start_ts_epoch_ms", "event_end_ts_epoch_ms",
        "ingest_ts_epoch_ms",
        # source timeline (NOT epoch) - if consumer renders these as epoch => 1970
        "clip_start_time", "clip_end_time",
        "source_window_start_msec", "source_window_end_msec",
    ]

    print(f"\n[DIRECT_UPLOAD/TIMEDBG] {tag}", flush=True)
    for k in keys:
        if k in meta:
            v = meta.get(k)
            print(f"  - {k}: {v} ({_classify_epoch(v)}) kst={_to_kst_str(v)}", flush=True)


def _apply_epoch_sec_workaround_inplace(meta: Dict[str, Any]) -> None:
    """
    TEMP WORKAROUND:
      - Some consumers treat *_ts_ms as epoch seconds (bug) -> show 1970 if value is ms.
      - We overwrite *_ts_ms with seconds, and preserve real epoch ms in *_ts_epoch_ms.
    """
    for k in ("start_ts_ms", "end_ts_ms", "event_start_ts_ms", "event_end_ts_ms", "ingest_ts_ms"):
        v = meta.get(k, None)
        if isinstance(v, (int, float)):
            # preserve real ms if not already preserved
            k_preserve = k.replace("_ts_ms", "_ts_epoch_ms")
            if k_preserve not in meta:
                meta[k_preserve] = int(v)
            # overwrite with sec
            meta[k] = int(v) // 1000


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

    # --- pre-upload meta inspection & workaround (writes back to meta.json) ---
    meta_fp = job_dir / "meta.json"
    try:
        if meta_fp.exists():
            raw_meta: Dict[str, Any] = json.loads(meta_fp.read_text(encoding="utf-8"))
            _dump_time_fields("raw_meta (before workaround)", raw_meta)

            # Apply workaround by overwriting *_ts_ms to seconds + preserve *_ts_epoch_ms
            _apply_epoch_sec_workaround_inplace(raw_meta)

            _dump_time_fields("raw_meta (after workaround)", raw_meta)

            # Write back so the uploader (which rereads meta.json) will send the swapped values
            meta_fp.write_text(json.dumps(raw_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            print(f"[DIRECT_UPLOAD/TIMEDBG] meta.json not found in {job_dir}", flush=True)
    except Exception as e:
        print(f"[DIRECT_UPLOAD/TIMEDBG] meta preprocess failed: {type(e).__name__}: {e}", flush=True)

    # uploader config: pass headers if supported by HttpUploaderConfig
    try:
        cfg = HttpUploaderConfig(endpoint=endpoint, token=token, extra_headers=headers)
    except TypeError:
        # backward compatibility if extra_headers not supported
        cfg = HttpUploaderConfig(endpoint=endpoint, token=token)  # type: ignore

    uploader = HttpUploader(cfg=cfg)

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
