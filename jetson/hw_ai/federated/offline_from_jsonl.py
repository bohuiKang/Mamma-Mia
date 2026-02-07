from __future__ import annotations

import os
from dataclasses import asdict
from typing import Any, Dict, Optional, Union

from hw_ai.clip.offline_meta_only import (
    OfflineMetaOnlyConfig,
    run_offline_meta_only_from_jsonl,
)
from hw_ai.upload.direct_upload import upload_latest_event_immediate

from .runtime import InferContext


def _normalize_headers(headers: Optional[Union[str, Dict[str, str]]]) -> Optional[Dict[str, str]]:
    if not headers:
        return None
    if isinstance(headers, str):
        # edge_web.py에서 Authorization만 뽑아 저장하는 케이스 대응
        return {"Authorization": headers}
    if isinstance(headers, dict):
        return {str(k): str(v) for k, v in headers.items()}
    return None


def infer_video_offline_from_jsonl(
    *,
    uri: str,
    dets_jsonl: str,
    raw_text: str,
    seconds: float,
    fps: float,
    out_dir: str,
    cctv_id: str = "cam-sample",
    search_id: str = "search-sample",
    priority: int = 1,
    pre_ms: int = 5000,
    post_ms: int = 5000,
    min_hits: int = 5,
    max_gap_ms: int = 1200,
    complete: bool = True,  # NEW: ai_worker.py가 넘김
    headers: Optional[Union[str, Dict[str, str]]] = None,  # NEW: ai_worker.py가 넘김
    upload: bool = True,  # NEW: SEARCH는 생성 후 즉시 업로드
    upload_endpoint: Optional[str] = None,
    upload_token: Optional[str] = None,
    event_id: Optional[int] = 0,
    ctx: Optional[InferContext] = None,
) -> Dict[str, Any]:
    _ = ctx

    cfg = OfflineMetaOnlyConfig(
        seconds=float(seconds),
        fps=float(fps),
        out_dir=str(out_dir),
        cctv_id=str(cctv_id),
        search_id=str(search_id),
        priority=int(priority),
        pre_ms=int(pre_ms),
        post_ms=int(post_ms),
        min_hits=int(min_hits),
        max_gap_ms=int(max_gap_ms),
    )

    res = run_offline_meta_only_from_jsonl(
        uri=str(uri),
        dets_jsonl=str(dets_jsonl),
        cfg=cfg,
        raw_text=str(raw_text),
        event_id=event_id,
    )

    upload_result = None
    ok = True

    if upload:
        endpoint = upload_endpoint or os.environ.get("UPLOAD_ENDPOINT", "")
        token = upload_token or os.environ.get("UPLOAD_TOKEN", "")
        if not endpoint:
            ok = False
            upload_result = {"ok": False, "type": "config", "msg": "UPLOAD_ENDPOINT missing"}
        else:
            upload_result = upload_latest_event_immediate(
                event_root=str(out_dir),
                endpoint=str(endpoint),
                token=str(token),
                headers=_normalize_headers(headers),
                complete=complete,
            )
            ok = bool(upload_result.get("ok"))

    return {
        "ok": ok,
        "pipeline": "offline_from_jsonl_in_process",
        "uri": str(uri),
        "dets_jsonl": str(dets_jsonl),
        "raw_text": str(raw_text),
        "cfg": asdict(cfg),
        "result": res,
        "out_dir": str(out_dir),
        "complete": bool(complete),
        "upload": upload_result,
    }
