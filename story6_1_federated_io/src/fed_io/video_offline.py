from __future__ import annotations

import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, Optional

from .runtime import InferContext
from .offline_from_jsonl import infer_video_offline_from_jsonl


@dataclass(frozen=True)
class OfflineVideoInferConfig:
    # NOTE: offline is assumed to use realtime dets jsonl (NO YOLO).
    seconds: float = 10.0
    fps: float = 5.0
    out_dir: str = "outputs/events"

    camera_id: str = "cam-sample"
    search_id: str = "search-sample"
    priority: int = 1

    pre_ms: int = 5000
    post_ms: int = 5000

    min_hits: int = 5
    max_gap_ms: int = 1200


def infer_video_offline(
    cfg: OfflineVideoInferConfig,
    uri: str,
    *,
    dets_jsonl: str,
    ctx: Optional[InferContext] = None,
    out_path: Path = Path("outputs/fed_results/offline_video_results.json"),
) -> Dict[str, Any]:
    """
    Recommended offline path:
      - inputs: video uri + realtime dets jsonl
      - in-process: ByteTrack -> EventSelector -> ClipWriter
      - no subprocess
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    res = infer_video_offline_from_jsonl(
        uri=str(uri),
        dets_jsonl=str(dets_jsonl),
        seconds=float(cfg.seconds),
        fps=float(cfg.fps),
        out_dir=str(cfg.out_dir),
        camera_id=str(cfg.camera_id),
        search_id=str(cfg.search_id),
        priority=int(cfg.priority),
        pre_ms=int(cfg.pre_ms),
        post_ms=int(cfg.post_ms),
        min_hits=int(cfg.min_hits),
        max_gap_ms=int(cfg.max_gap_ms),
        ctx=ctx,
    )

    result: Dict[str, Any] = {
        "ok": True,
        "pipeline": "offline_video_from_jsonl_in_process",
        "uri": str(uri),
        "dets_jsonl": str(dets_jsonl),
        "cfg": asdict(cfg),
        "elapsed_ms": int((time.time() - t0) * 1000),
        "out_dir": str(cfg.out_dir),
        "detail": res,
    }

    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
