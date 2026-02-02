from __future__ import annotations

from dataclasses import asdict
from typing import Dict, Any, Optional

from hw_ai.clip.offline_meta_only import (
    OfflineMetaOnlyConfig,
    run_offline_meta_only_from_jsonl,
)

from .runtime import InferContext


def infer_video_offline_from_jsonl(
    *,
    uri: str,
    dets_jsonl: str,
    seconds: float,
    fps: float,
    out_dir: str,
    camera_id: str = "cam-sample",
    search_id: str = "search-sample",
    priority: int = 1,
    pre_ms: int = 5000,
    post_ms: int = 5000,
    min_hits: int = 5,
    max_gap_ms: int = 1200,
    ctx: Optional[InferContext] = None,
) -> Dict[str, Any]:
    """
    In-process offline pipeline using realtime dets jsonl (NO YOLO).

    NOTE:
    - ctx(InferContext) is currently unused in jsonl-based offline flow
    because detections are reused from input jsonl (YOLO not invoked).
    - Reserved for future extensions (e.g., CLIP/Qwen or unified runtime handling).
    - ctx is reserved for future (CLIP/Qwen policy), kept to match story6 surface.
    """
    _ = ctx  # reserved

    cfg = OfflineMetaOnlyConfig(
        seconds=float(seconds),
        fps=float(fps),
        out_dir=str(out_dir),
        camera_id=str(camera_id),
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
    )

    return {
        "ok": True,
        "pipeline": "offline_from_jsonl_in_process",
        "uri": str(uri),
        "dets_jsonl": str(dets_jsonl),
        "cfg": asdict(cfg),
        "result": res,
        "out_dir": str(out_dir),
    }
