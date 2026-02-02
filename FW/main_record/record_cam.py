#!/usr/bin/env python3
from __future__ import annotations
import os
import sys
import argparse

from .config import Config
from capture.recorder import Recorder
from utils.time import parse_time_any
from search.service import extract_clip

def build_parser():
    p = argparse.ArgumentParser(description="USB CCTV Recorder + Time-range Clip Extractor (modularized)")
    sub = p.add_subparsers(dest="cmd")

    r = sub.add_parser("record", help="Start recording")
    r.add_argument("--device", default=None) #default="/dev/video0")
    r.add_argument("--cctv_id", default=None) # default="cam01")
    r.add_argument("--root", default=None) # default="/mnt/cctv/cam01")
    r.add_argument("--width", type=int, default=None) # default=1280)
    r.add_argument("--height", type=int, default=None) # default=720)
    r.add_argument("--source-native-fps", type=int, default=None) # default=15)
    r.add_argument("--segment-seconds", type=int, default=None) # default=10)
    r.add_argument("--retention-days", type=int, default=None) # default=7)
    r.add_argument("--min-free-percent", type=float, default=None) # default=10.0)
    r.add_argument("--min-free-gb", type=float, default=None) #default=5.0)
    r.add_argument("--mode", default=None) # default="auto")  # auto|h264|mjpeg|raw
    r.add_argument("--bitrate-kbps", type=int, default=None) # default=1500)

    e = sub.add_parser("extract", help="Extract clip by time range")
    e.add_argument("--root", default="/mnt/cctv/cam01", help="root that contains metadata.sqlite3")
    e.add_argument("--cam-id", default="cam01")
    e.add_argument("--start", required=True, help="ISO (recommended) or epoch ms")
    e.add_argument("--end", required=True, help="ISO (recommended) or epoch ms")
    e.add_argument("--out", required=True, help="output mp4 path")
    e.add_argument("--temp-dir", default="/tmp/cctv_clip")
    e.add_argument("--fast", action="store_true", help="fast cut (-c copy) may be inaccurate")

    return p

def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.cmd is None:
        parser.print_help()
        sys.exit(2)

    if args.cmd == "record":
        base = Config()
        cfg = Config(
            device=args.device if args.device is not None else base.device,
            cctv_id=args.cctv_id if args.cctv_id is not None else base.cctv_id,
            root_dir=args.root if args.root is not None else base.root_dir,
            width=args.width if args.width is not None else base.width,
            height=args.height if args.height is not None else base.height,
            source_native_fps=args.source_native_fps if args.source_native_fps is not None else base.source_native_fps,
            raw_fps=getattr(args, "raw_fps", None) if getattr(args, "raw_fps", None) is not None else base.raw_fps,
            segment_seconds=args.segment_seconds if args.segment_seconds is not None else base.segment_seconds,
            retention_days=args.retention_days if args.retention_days is not None else base.retention_days,
            min_free_percent=args.min_free_percent if args.min_free_percent is not None else base.min_free_percent,
            min_free_gb=args.min_free_gb if args.min_free_gb is not None else base.min_free_gb,
            mode=args.mode if args.mode is not None else base.mode,
            bitrate_kbps=args.bitrate_kbps if args.bitrate_kbps is not None else base.bitrate_kbps,
        )
        Recorder(cfg).start()
        return

    if args.cmd == "extract":
        start_ms = parse_time_any(args.start)
        end_ms = parse_time_any(args.end)
        if end_ms <= start_ms:
            raise RuntimeError("end must be greater than start")

        db_path = os.path.join(args.root, "metadata.sqlite3")
        out = extract_clip(
            db_path=db_path,
            cctv_id=args.cctv_id,
            start_ms=start_ms,
            end_ms=end_ms,
            out_path=args.out,
            temp_dir=args.temp_dir,
            reencode=(not args.fast),
        )
        print(f"Clip created: {out}")
        return

if __name__ == "__main__":
    main()
