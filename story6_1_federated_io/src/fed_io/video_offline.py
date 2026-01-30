from __future__ import annotations

import json
import os
import sys
import time
import subprocess
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, Optional


def _find_repo_root(start: Path) -> Path:
    """
    repo root 추정:
    - 가장 먼저 발견되는 .git 디렉토리 기준
    - 없으면 start의 부모를 타고 올라가며 탐색
    """
    p = start.resolve()
    for cur in [p] + list(p.parents):
        if (cur / ".git").exists():
            return cur
    # fallback: 파일 기준 상위 3단 정도 (프로젝트 구조에 맞춰 조정 가능)
    return p.parents[2] if len(p.parents) >= 3 else p.parent


@dataclass(frozen=True)
class OfflineVideoInferConfig:
    text: str = "a person"

    # smoke(test)가 아니라 src/cli 엔트리포인트를 사용
    entry_module: str = "story5_1_clip.src.cli.event_to_clip_meta_only"

    seconds: float = 10.0
    fps: float = 5.0
    out_dir: str = "outputs/events"
    text_filter: bool = False
    clip_fp16: bool = True

    # NEW: realtime det jsonl 주입 (있으면 YOLO 스킵)
    dets_jsonl: Optional[str] = None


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

    # repo root 고정(현재 파일 위치 기반)
    repo_root = _find_repo_root(Path(__file__).resolve())

    cmd = [
        sys.executable,
        "-m",
        cfg.entry_module,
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
    if cfg.dets_jsonl:
        cmd += ["--dets_jsonl", str(cfg.dets_jsonl)]

    env = os.environ.copy()

    # cwd에 의존하는 "." 대신, repo_root를 명시
    # 기존 PYTHONPATH가 있다면 보존하며 앞에 repo_root를 추가
    prev_pp = env.get("PYTHONPATH", "")
    repo_pp = str(repo_root)
    env["PYTHONPATH"] = repo_pp if not prev_pp else repo_pp + os.pathsep + prev_pp

    t0 = time.time()
    cp = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(repo_root),   # 핵심: 실행 컨텍스트 고정
    )

    result: Dict[str, Any] = {
        "ok": (cp.returncode == 0),
        "pipeline": "offline_video_e2e_story5_1",
        "uri": uri,
        "cfg": asdict(cfg),
        "repo_root": str(repo_root),
        "cmd": [str(x) for x in cmd],
        "returncode": cp.returncode,
        "stdout_tail": cp.stdout[-8000:],
        "stderr_tail": cp.stderr[-8000:],
        "elapsed_ms": int((time.time() - t0) * 1000),
        "artifacts_hint": str((repo_root / cfg.out_dir).resolve()),
    }

    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result