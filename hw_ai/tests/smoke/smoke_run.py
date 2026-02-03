from __future__ import annotations

from pathlib import Path

from hw_ai.federated.video_realtime import RealtimeVideoInferConfig, infer_video_realtime
from hw_ai.federated.offline_from_jsonl import infer_video_offline_from_jsonl
from hw_ai.federated.runtime import InferContext


def _run_case(raw_text: str) -> None:
    uri = "assets/sample.mp4"
    out_jsonl = Path("outputs/fed_results/realtime_video_results.jsonl")

    print(f"[smoke] realtime ... raw_text={raw_text!r}")
    with InferContext() as ctx:
        r = infer_video_realtime(
            RealtimeVideoInferConfig(seconds=10.0, fps=5.0),
            uri,
            raw_text=raw_text,
            ctx=ctx,
            out_path=out_jsonl,
        )
    print("realtime ok:", r.get("ok"), "out:", out_jsonl)

    print(f"[smoke] offline (from jsonl) ... raw_text={raw_text!r}")
    o = infer_video_offline_from_jsonl(
        uri=uri,
        dets_jsonl=str(out_jsonl),
        raw_text=raw_text,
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


def main() -> None:
    # 1) 빈 쿼리 = 전체 탐지(legacy)
    _run_case("")

    # 2) 쿼리 있음 = 검색 모드(match_scores)
    _run_case("a person")


if __name__ == "__main__":
    main()
