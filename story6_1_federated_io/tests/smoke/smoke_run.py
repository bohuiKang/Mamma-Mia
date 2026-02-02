from __future__ import annotations

from pathlib import Path

from story6_1_federated_io.src.fed_io import (
    InferContext,
    RealtimeVideoInferConfig,
    OfflineVideoInferConfig,
    infer_video_realtime,
    infer_video_offline,
)


def main():
    uri = "assets/sample.mp4"
    dets_jsonl = Path("outputs/fed_results/realtime_video_results.jsonl")

    with InferContext() as ctx:
        print("[smoke] realtime ...")
        r1 = infer_video_realtime(
            RealtimeVideoInferConfig(seconds=2, fps=2),
            uri=uri,
            ctx=ctx,
            out_path=dets_jsonl,
        )
        print("realtime ok:", r1["ok"], "out:", r1["out_path"])

        print("[smoke] offline (from jsonl, in-process) ...")
        r2 = infer_video_offline(
            OfflineVideoInferConfig(seconds=5, fps=2, out_dir="outputs/events"),
            uri=uri,
            dets_jsonl=str(dets_jsonl),
            ctx=ctx,
        )
        print("offline ok:", r2["ok"], "out_dir:", r2["out_dir"])


if __name__ == "__main__":
    main()
