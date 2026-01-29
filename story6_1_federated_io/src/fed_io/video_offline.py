from __future__ import annotations

import json
import os
import sys
import time
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, Optional


@dataclass(frozen=True)
class OfflineVideoInferConfig:
    text: str = "a person"

    # 원래 e2e(영상->event/meta/thumb) 스크립트
    script: str = "story5_1_clip/tests/smoke/smoke_event_to_clip_meta_only.py"

    # e2e 파라미터(필요한 것만 노출)
    seconds: float = 10.0
    fps: float = 5.0
    out_dir: str = "outputs/events"
    text_filter: bool = False
    clip_fp16: bool = True


def infer_video_offline(
    cfg: OfflineVideoInferConfig,
    uri: str,
    out_path: Path = Path("outputs/fed_results/offline_video_results.json"),
) -> Dict[str, Any]:
    """
    입력: 영상 uri
    출력:
      - story5_1_clip e2e 실행(stdout/stderr tail 포함) + out_path(json) 저장
      - 결과 dict 반환
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        cfg.script,
        "--uri", uri,
        "--seconds", str(cfg.seconds),
        "--fps", str(cfg.fps),
        "--out_dir", str(cfg.out_dir),
        "--text", cfg.text,
    ]
    if cfg.text_filter:
        cmd.append("--text_filter")
    if cfg.clip_fp16:
        cmd.append("--clip_fp16")

    env = os.environ.copy()
    env["PYTHONPATH"] = "."

    t0 = time.time()
    cp = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )

    result: Dict[str, Any] = {
        "ok": (cp.returncode == 0),
        "pipeline": "offline_video_e2e_story5_1",
        "uri": uri,
        "cfg": asdict(cfg),
        "cmd": [str(x) for x in cmd],
        "returncode": cp.returncode,
        "stdout_tail": cp.stdout[-8000:],
        "stderr_tail": cp.stderr[-8000:],
        "elapsed_ms": int((time.time() - t0) * 1000),
        "artifacts_hint": str(cfg.out_dir),
    }

    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
