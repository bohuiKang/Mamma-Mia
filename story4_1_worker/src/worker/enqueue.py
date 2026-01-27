from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .io_utils import atomic_rename, copytree_overwrite
from .queue_paths import QueuePaths, default_queue_paths


def _read_event_id(event_dir: Path) -> str:
    meta_path = event_dir / "meta.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"meta.json not found: {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    event_id = meta.get("event_id")
    if not event_id or not isinstance(event_id, str):
        raise ValueError("meta.json must contain string field: event_id")
    return event_id


def enqueue_event_package(
    event_dir: Path,
    queue: Optional[QueuePaths] = None,
    *,
    mode: str = "copy",  # copy | move
) -> Path:
    queue = queue or default_queue_paths()
    queue.ensure()

    event_dir = Path(event_dir)
    if not event_dir.exists():
        raise FileNotFoundError(f"event_dir not found: {event_dir}")

    event_id = _read_event_id(event_dir)
    dst = queue.pending / event_id

    if dst.exists():
        return dst  # idempotent

    if mode == "copy":
        copytree_overwrite(event_dir, dst)
        return dst

    if mode == "move":
        atomic_rename(event_dir, dst)
        return dst

    raise ValueError(f"unknown mode={mode}")
