from __future__ import annotations

from story6_1_federated_io.src.fed_io import (
    RealtimeVideoInferConfig,
    OfflineVideoInferConfig,
    infer_video_realtime,
    infer_video_offline,
)

def main():
    uri = "assets/sample.mp4"

    print("[smoke] realtime...")
    r1 = infer_video_realtime(RealtimeVideoInferConfig(seconds=2, fps=2), uri=uri)
    print("realtime ok:", r1["ok"], "out:", r1["out_path"])

    print("[smoke] offline...")
    r2 = infer_video_offline(
        OfflineVideoInferConfig(
            text="a person",
            seconds=5,
            fps=5,
            dets_jsonl="outputs/fed_results/realtime_video_results.jsonl",
        ),
        uri=uri,
    )
    print("offline ok:", r2["ok"], "returncode:", r2["returncode"])
    if not r2["ok"]:
        print(r2["stderr_tail"][:400])

if __name__ == "__main__":
    main()
