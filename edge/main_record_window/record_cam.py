#!/usr/bin/env python3
from __future__ import annotations
import os
import sys
import argparse
from pathlib import Path

from fw_config import Config
from capture.recorder import Recorder
from fw_utils.fw_time import parse_time_any
from search.service import extract_clip

def build_parser():
    p = argparse.ArgumentParser(description="Windows CCTV Recorder + Time-range Clip Extractor (FFmpeg dshow)")
    sub = p.add_subparsers(dest="cmd")
    base = Config()
    project_root = Path(__file__).resolve().parents[1]

    r = sub.add_parser("record", help="Start recording")
    r.add_argument("--device", default=base.device, help='DirectShow video device name. Use "default" or run tools/list_devices.py')
    r.add_argument("--cctv_id", default=base.cctv_id)
    r.add_argument("--root", default=base.root_dir)
    r.add_argument("--width", type=int, default=base.width)
    r.add_argument("--height", type=int, default=base.height)
    r.add_argument("--source-native-fps", type=int, default=base.source_native_fps)
    r.add_argument("--segment-seconds", type=int, default=base.segment_seconds)
    r.add_argument("--retention-days", type=int, default=base.retention_days)
    r.add_argument("--min-free-percent", type=float, default=base.min_free_percent)
    r.add_argument("--min-free-gb", type=float, default=base.min_free_gb)
    r.add_argument("--bitrate-kbps", type=int, default=base.bitrate_kbps)

    e = sub.add_parser("extract", help="Extract clip by time range")
    e.add_argument("--root", default=str(project_root), help="root that contains instance/edge_system.db")
    e.add_argument("--root", default=base.root_dir, help="root that contains metadata.sqlite3")
    e.add_argument("--cctv_id", default=base.cctv_id)
    e.add_argument("--start", required=True, help="ISO (recommended) or epoch ms")
    e.add_argument("--end", required=True, help="ISO (recommended) or epoch ms")
    e.add_argument("--out", required=True, help="output mp4 path")
    e.add_argument("--temp-dir", default="./_tmp_clip")
    e.add_argument("--fast", action="store_true", help="fast cut (-c copy) may be inaccurate")

    return p

def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.cmd is None:
        parser.print_help()
        sys.exit(2)

    if args.cmd == "record":
        cfg = Config(
            device=args.device,
            cctv_id=args.cctv_id,
            root_dir=args.root,
            width=args.width,
            height=args.height,
            source_native_fps=args.source_native_fps,
            segment_seconds=args.segment_seconds,
            retention_days=args.retention_days,
            min_free_percent=args.min_free_percent,
            min_free_gb=args.min_free_gb,
            bitrate_kbps=args.bitrate_kbps,
        )
        Recorder(cfg).start()
        return

    if args.cmd == "extract":
        start_ms = parse_time_any(args.start)
        end_ms = parse_time_any(args.end)
        if end_ms <= start_ms:
            raise RuntimeError("end must be greater than start")

        db_path = os.path.join(args.root, "instance", "edge_system.db")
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
