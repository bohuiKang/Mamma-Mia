from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


def now_ts() -> int:
    return int(time.time())


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json_atomic(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def remove_dir_tree(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)


def safe_mkdir_empty(path: Path) -> None:
    if path.exists():
        raise FileExistsError(f"Already exists: {path}")
    path.mkdir(parents=True, exist_ok=False)


def move_dir_atomic_overwrite(src: Path, dst: Path) -> None:
    """
    Windows-friendly: remove dst first if exists then move.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        remove_dir_tree(dst)
    os.replace(src, dst)


@dataclass(frozen=True)
class JobQueuePaths:
    root: Path

    @property
    def pending(self) -> Path:
        return self.root / "pending"

    @property
    def running(self) -> Path:
        return self.root / "running"

    @property
    def done(self) -> Path:
        return self.root / "done"

    @property
    def failed(self) -> Path:
        return self.root / "failed"

    def ensure(self) -> None:
        self.pending.mkdir(parents=True, exist_ok=True)
        self.running.mkdir(parents=True, exist_ok=True)
        self.done.mkdir(parents=True, exist_ok=True)
        self.failed.mkdir(parents=True, exist_ok=True)


def find_existing_job(paths: JobQueuePaths, job_id: str) -> Optional[Path]:
    for base in (paths.pending, paths.running, paths.done, paths.failed):
        p = base / job_id
        if p.exists():
            return p
    return None
