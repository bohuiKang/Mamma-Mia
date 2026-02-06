from __future__ import annotations
import os
import shutil
import subprocess
import sqlite3
from typing import List

from fw_db.repo import SegmentRepo


def ensure_ffmpeg() -> None:
    for cmd in ("ffmpeg", "ffprobe"):
        if shutil.which(cmd) is None:
            raise RuntimeError(f"{cmd} not found. Install: sudo apt-get install -y ffmpeg")


def ffprobe_duration_sec(path: str) -> float:
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path],
        text=True,
        capture_output=True,
    )
    if p.returncode != 0:
        return 0.0
    try:
        return float(p.stdout.strip())
    except Exception:
        return 0.0


def extract_clip(
    *,
    db_path: str,
    cctv_id: str,
    start_ms: int,
    end_ms: int,
    out_path: str,
    temp_dir: str,
    reencode: bool = True,
) -> str:
    """Extract a clip for [start_ms, end_ms) by querying overlapping segments and cutting with ffmpeg."""
    ensure_ffmpeg()
    os.makedirs(temp_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)
    try:
        repo = SegmentRepo(conn)
        rows = repo.query_overlap(cctv_id, start_ms=start_ms, end_ms=end_ms)
        if not rows:
            raise RuntimeError("No overlapping segments for requested time range.")

        parts: List[str] = []

        for i, row in enumerate(rows, start=1):
            seg_path = row.source_path
            if not os.path.exists(seg_path):
                repo.mark_deleted(seg_path, "missing")
                continue

            seg_start_ms = row.segment_start_ts_ms
            seg_end_ms = row.segment_end_ts_ms
            if seg_end_ms is None:
                dur = ffprobe_duration_sec(seg_path)
                seg_end_ms = seg_start_ms + int(dur * 1000)

            cut_start_ms = max(start_ms, seg_start_ms)
            cut_end_ms = min(end_ms, seg_end_ms)
            if cut_end_ms <= cut_start_ms:
                continue

            offset_start = (cut_start_ms - seg_start_ms) / 1000.0
            duration = (cut_end_ms - cut_start_ms) / 1000.0  # ✅ -t 로 쓸 duration

            part_path = os.path.join(temp_dir, f"part_{i:03d}.mp4")

            if reencode:
                cmd = [
                    "ffmpeg", "-hide_banner", "-y",
                    "-i", seg_path,
                    "-ss", f"{offset_start:.3f}",
                    "-t", f"{duration:.3f}",
                    "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-movflags", "+faststart",
                    part_path,
                ]
            else:
                # 빠르지만 키프레임 문제로 정확도가 떨어질 수 있음
                cmd = [
                    "ffmpeg", "-hide_banner", "-y",
                    "-ss", f"{offset_start:.3f}",
                    "-t", f"{duration:.3f}",
                    "-i", seg_path,
                    "-an", "-c", "copy",
                    part_path,
                ]

            r = subprocess.run(cmd, text=True, capture_output=True)
            if r.returncode != 0:
                raise RuntimeError(f"ffmpeg failed:\n{r.stderr}")

            parts.append(part_path)

        if not parts:
            raise RuntimeError("No parts extracted (missing files or empty intersections).")

        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

        if len(parts) == 1:
            shutil.copy2(parts[0], out_path)
            return out_path

        list_path = os.path.join(temp_dir, "concat_list.txt")
        with open(list_path, "w", encoding="utf-8") as f:
            for p in parts:
                f.write(f"file '{p}'\n")

        cmd_concat = ["ffmpeg", "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", out_path]
        r = subprocess.run(cmd_concat, text=True, capture_output=True)
        if r.returncode == 0:
            return out_path

        # fallback: concat filter + reencode
        inputs = []
        for p in parts:
            inputs += ["-i", p]
        vlabels = "".join([f"[{i}:v]" for i in range(len(parts))])
        filter_complex = f"{vlabels}concat=n={len(parts)}:v=1:a=0[v]"
        cmd_fallback = [
            "ffmpeg", "-hide_banner", "-y", *inputs,
            "-filter_complex", filter_complex,
            "-map", "[v]", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-movflags", "+faststart",
            out_path,
        ]
        r2 = subprocess.run(cmd_fallback, text=True, capture_output=True)
        if r2.returncode != 0:
            raise RuntimeError(f"concat fallback failed:\n{r2.stderr}")

        return out_path
    finally:
        try:
            conn.close()
        except Exception:
            pass
