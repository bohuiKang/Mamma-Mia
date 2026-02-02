from __future__ import annotations

import argparse
import json
import time
import uuid
from pathlib import Path

import cv2


def _now_ms() -> int:
    return int(time.time() * 1000)


def _make_event_id() -> str:
    # Robust unique id for parallel / fast local e2e
    # Example: smk-173...-a1b2c3d4
    return f"smk-{time.time_ns()}-{uuid.uuid4().hex[:8]}"
def _write_thumb(video_path: Path, out_jpg: Path) -> None:
    cap = cv2.VideoCapture(str(video_path))
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        raise RuntimeError(f"failed to read first frame from {video_path}")
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(out_jpg), frame)
    if not ok:
        raise RuntimeError(f"failed to write thumb: {out_jpg}")


def _copy_or_trim_clip(video_path: Path, out_mp4: Path, max_seconds: float | None) -> None:
    """
    For speed:
      - if max_seconds is None: just copy bytes (fastest)
      - else: re-encode first max_seconds using cv2 VideoWriter
    """
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    if max_seconds is None:
        out_mp4.write_bytes(video_path.read_bytes())
        return

    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    if w <= 0 or h <= 0:
        cap.release()
        raise RuntimeError("invalid video size")

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_mp4), fourcc, fps, (w, h))

    max_frames = int(fps * max_seconds)
    n = 0
    while n < max_frames:
        ok, frame = cap.read()
        if not ok or frame is None:
            break
        writer.write(frame)
        n += 1

    writer.release()
    cap.release()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", default="assets/sample.mp4", help="input video path")
    ap.add_argument("--out-root", default="outputs/events", help="output root")
    ap.add_argument("--camera-id", default="cam-smoke", help="camera id for meta")
    ap.add_argument("--trim-sec", type=float, default=0.0, help="if >0, re-encode first N seconds; else copy entire file")
    args = ap.parse_args()

    src = Path(args.uri)
    if not src.exists():
        raise FileNotFoundError(src)

    event_id = _make_event_id()
    out_dir = Path(args.out_root) / event_id
    out_dir.mkdir(parents=True, exist_ok=True)

    thumb = out_dir / "thumb.jpg"
    clip = out_dir / "clip.mp4"
    meta_path = out_dir / "meta.json"

    _write_thumb(src, thumb)

    max_seconds = None if args.trim_sec <= 0 else args.trim_sec
    _copy_or_trim_clip(src, clip, max_seconds=max_seconds)

    # Minimal meta with compatibility fields
    meta = {
        "schema_version": "v1",
        "event_id": event_id,
        "track_id": 0,
        "camera_id": args.camera_id,
        "start_ts_ms": _now_ms(),
        "end_ts_ms": _now_ms(),
        "pre_ms": 5000,
        "post_ms": 5000,
        "reason": "smoke",
        "frames_seen": 0,
        "x1": 0.0, "y1": 0.0, "x2": 0.0, "y2": 0.0,
        "score": 0.0,
        "cls": 0,
        "source_uri": str(src),
        "storage_type": "filesystem",
        # edge-local paths (will be rewritten by redis ingest to refs)
        "image_path": str(thumb),
        "video_path": str(clip),
    }

    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[OK] event_dir={out_dir}")
    print(f"  - {thumb}")
    print(f"  - {clip}")
    print(f"  - {meta_path}")


if __name__ == "__main__":
    main()
