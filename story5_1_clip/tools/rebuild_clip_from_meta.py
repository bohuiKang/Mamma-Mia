from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2


def _probe_video(path: Path):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()
    return fps, w, h, n


def rebuild_from_meta(meta_path: str, verbose: bool = False) -> None:
    meta_path = Path(meta_path)
    assert meta_path.exists(), f"meta not found: {meta_path}"

    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    event_dir = meta_path.parent
    clip_path = event_dir / "clip.mp4"
    out_path = event_dir / "rebuilt.mp4"

    if not clip_path.exists():
        raise RuntimeError(f"clip.mp4 not found next to meta: {clip_path}")

    info = _probe_video(clip_path)
    if info is None:
        raise RuntimeError(f"cannot open clip: {clip_path}")
    fps, w, h, n = info

    # FPS fallback (some containers report 0)
    if not fps or fps <= 0:
        fps = float(meta.get("fps", 10.0)) if "fps" in meta else 10.0

    cap = cv2.VideoCapture(str(clip_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open clip: {clip_path}")

    fourcc = cv2.VideoWriter_fourcc(*"avc1")
    vw = cv2.VideoWriter(str(out_path), fourcc, float(fps), (w, h))
    if not vw.isOpened():
        cap.release()
        raise RuntimeError(f"VideoWriter open failed: {out_path}")

    written = 0
    while True:
        ok, frame = cap.read()
        if not ok or frame is None:
            break
        vw.write(frame)
        written += 1
        if verbose and written % 60 == 0:
            print(f"[WRITE] frames={written}")

    cap.release()
    vw.release()

    if written == 0:
        raise RuntimeError("rebuilt finished but wrote 0 frames (clip decode failed).")

    if verbose:
        approx_sec = (written / fps) if fps > 0 else 0.0
        print(
            f"REBUILT OK (B-mode=clip): {out_path}\n"
            f"  clip        : {clip_path}\n"
            f"  fps         : {fps}\n"
            f"  frames_in   : {n}\n"
            f"  frames_out  : {written}\n"
            f"  approx_sec  : {approx_sec:.2f}\n"
            f"  note        : source_window_* ignored in B-mode"
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True, help="path to meta.json")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    rebuild_from_meta(args.meta, verbose=args.verbose)


if __name__ == "__main__":
    main()
