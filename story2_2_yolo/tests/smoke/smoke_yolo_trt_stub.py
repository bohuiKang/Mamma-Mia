from __future__ import annotations

import argparse

from story2_2_yolo.src.yolo.yolo_runner import YoloRunner, YoloConfig

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    args = ap.parse_args()

    try:
        _ = YoloRunner(YoloConfig(backend="tensorrt", engine_path=args.engine))
    except NotImplementedError as e:
        print("OK (expected):", e)
        return

    raise SystemExit("Unexpected: TensorRT backend should be stubbed right now")

if __name__ == "__main__":
    main()
