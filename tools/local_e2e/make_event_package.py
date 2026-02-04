#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from uuid import uuid4


def _now_ms() -> int:
    return int(time.time() * 1000)


def _make_event_id() -> str:
    return f"evt-{uuid4().hex[:12]}"


def _write_thumb(src: Path, out: Path):
    # dummy thumbnail writer (compat)
    out.write_bytes(b"")


def _copy_or_trim_clip(src: Path, out: Path, max_seconds=None):
    # dummy clip copy (compat)
    out.write_bytes(src.read_bytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uri", default="assets/sample.mp4", help="input video path")
    ap.add_argument("--out-root", default="outputs/events", help="output root")

    # ✅ cctv_id 정식, camera_id는 deprecated alias
    ap.add_argument("--cctv-id", default=None, help="cctv id for meta")
    ap.add_argument("--camera-id", default=None, help="[deprecated] use --cctv-id")

    ap.add_argument("--trim-sec", type=float, default=0.0,
                    help="if >0, re-encode first N seconds; else copy entire file")
    args = ap.parse_args()

    # id 정규화
    cctv_id = args.cctv_id if args.cctv_id else (args.camera_id or "cam-smoke")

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

    # ✅ meta v1 (edge 기준)
    meta = {
        "schema_version": "v1",
        "event_id": event_id,
        "track_id": 0,

        # id
        "cctv_id": cctv_id,

        # timing
        "start_ts_ms": _now_ms(),
        "end_ts_ms": _now_ms(),
        "pre_ms": 5000,
        "post_ms": 5000,

        # state
        "reason": "smoke",
        "frames_seen": 0,
        "complete": True,

        # detection
        "bbox": [0.0, 0.0, 0.0, 0.0],
        "edge_score": 0.0,
        "cls": 0,

        # source / storage
        "source_path": str(src),
        "storage_type": "filesystem",

        # edge-local paths (will be rewritten by redis ingest)
        "image_path": str(thumb),
        "video_path": str(clip),
    }

    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"[OK] event_dir={out_dir}")
    print(f"  - {thumb}")
    print(f"  - {clip}")
    print(f"  - {meta_path}")


if __name__ == "__main__":
    main()
