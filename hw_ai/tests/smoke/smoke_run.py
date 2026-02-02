from __future__ import annotations

# Smoke runner (Windows-friendly).
# Run:
#   PYTHONPATH=. python hw_ai/tests/smoke/smoke_run.py
#
# What it does:
#   1) Runs realtime inference and writes dets jsonl to outputs/fed_results
#   2) Runs offline in-process pipeline from that jsonl into outputs/events
#
# NOTE:
# - Designed to work without TensorRT / Jetson (Windows smoke safe).

from pathlib import Path

from hw_ai.federated.video_realtime import RealtimeVideoInferConfig, infer_video_realtime
from hw_ai.federated.offline_from_jsonl import infer_video_offline_from_jsonl
from hw_ai.federated.runtime import InferContext


def main() -> None:
    uri = "assets/sample.mp4"
    out_jsonl = Path("outputs/fed_results/realtime_video_results.jsonl")

    print("[smoke] realtime ...")
    with InferContext() as ctx:
        r = infer_video_realtime(
            RealtimeVideoInferConfig(seconds=10.0, fps=5.0),
            uri,
            ctx=ctx,
            out_path=out_jsonl,
        )
    print("realtime ok:", r.get("ok"), "out:", out_jsonl)

    print("[smoke] offline (from jsonl, in-process) ...")
    o = infer_video_offline_from_jsonl(
        uri=uri,
        dets_jsonl=str(out_jsonl),
        seconds=10.0,
        fps=5.0,
        out_dir="outputs/events",
        camera_id="cam-sample",
        search_id="search-sample",
        priority=1,
        pre_ms=5000,
        post_ms=5000,
        min_hits=5,
        max_gap_ms=1200,
        ctx=None,
    )
    print("offline ok:", o.get("ok"), "out_dir:", o.get("out_dir"))


if __name__ == "__main__":
    main()
