from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict


@dataclass(frozen=True)
class UploadQueuePaths:
    root: Path

    @property
    def pending(self) -> Path:
        return self.root / "pending"

    @property
    def uploading(self) -> Path:
        return self.root / "uploading"

    @property
    def done(self) -> Path:
        return self.root / "done"

    @property
    def failed(self) -> Path:
        return self.root / "failed"

    def ensure(self) -> None:
        self.pending.mkdir(parents=True, exist_ok=True)
        self.uploading.mkdir(parents=True, exist_ok=True)
        self.done.mkdir(parents=True, exist_ok=True)
        self.failed.mkdir(parents=True, exist_ok=True)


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


def move_dir_atomic(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.replace(src, dst)


def copy_file_if_exists(src: Path, dst: Path) -> bool:
    if not src.exists():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def safe_mkdir_empty(path: Path) -> None:
    if path.exists():
        raise FileExistsError(f"Already exists: {path}")
    path.mkdir(parents=True, exist_ok=False)


def remove_dir_tree(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)


def move_dir_atomic_overwrite(src: Path, dst: Path) -> None:
    """
    Windows에서 dst가 이미 존재하면 os.replace가 PermissionError를 내는 경우가 있어
    dst를 먼저 제거 후 이동한다.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        remove_dir_tree(dst)
    os.replace(src, dst)
