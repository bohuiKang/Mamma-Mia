from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def _find_repo_root(p: Path) -> Path:
    """
    Best-effort repo root discovery (avoid fragile relative cwd).
    """
    cur = p
    while True:
        if (cur / ".git").exists() or (cur / "pyproject.toml").exists():
            return cur
        if cur.parent == cur:
            return p.parent
        cur = cur.parent


@dataclass(frozen=True)
class OfflineVideoInferConfig:
    seconds: float = 10.0
    fps: float = 5.0
    out_dir: str = "outputs/events"

    # offline meta-only inputs
    dets_jsonl: str = "outputs/fed_results/realtime_video_results.jsonl"
    camera_id: str = "cam-sample"
    search_id: str = "search-sample"
    priority: int = 1  # 1=realtime, 2=history
    pre_ms: int = 5000
    post_ms: int = 5000
    min_hits: int = 5
    max_gap_ms: int = 1200

    # NOTE: structure change may relocate this module; update if needed later.
    entry_module: str = "story5_1_clip.src.cli.event_to_clip_meta_only"

    # NEW: realtime det jsonl 주입 (있으면 YOLO 스킵)
    dets_jsonl: Optional[str] = None


def infer_video_offline(cfg: OfflineVideoInferConfig, uri: str) -> dict:
    """
    Run offline meta-only flow using dets_jsonl produced by realtime.
    """
    t0 = time.time()
    repo_root = _find_repo_root(Path(__file__).resolve())

    cmd = [
        sys.executable,
        "-m",
        cfg.entry_module,
        "--uri",
        str(uri),
        "--dets_jsonl",
        str(cfg.dets_jsonl),
        "--seconds",
        str(cfg.seconds),
        "--fps",
        str(cfg.fps),
        "--out_dir",
        str(cfg.out_dir),
        "--camera_id",
        str(cfg.camera_id),
        "--search_id",
        str(cfg.search_id),
        "--priority",
        str(cfg.priority),
        "--pre_ms",
        str(cfg.pre_ms),
        "--post_ms",
        str(cfg.post_ms),
        "--min_hits",
        str(cfg.min_hits),
        "--max_gap_ms",
        str(cfg.max_gap_ms),
    ]

    env = os.environ.copy()
    prev_pp = env.get("PYTHONPATH", "")
    repo_pp = str(repo_root)
    env["PYTHONPATH"] = repo_pp if not prev_pp else repo_pp + os.pathsep + prev_pp

    p = subprocess.run(
        cmd,
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
    )

    def _tail(s: Optional[str], n: int = 2000) -> str:
        if not s:
            return ""
        return s[-n:] if len(s) > n else s

    elapsed = time.time() - t0
    ok = p.returncode == 0
    return {
        "ok": ok,
        "returncode": int(p.returncode),
        "stdout_tail": _tail(p.stdout),
        "stderr_tail": _tail(p.stderr),
        "elapsed_sec": float(elapsed),
        "out_dir": str(cfg.out_dir),
    }
