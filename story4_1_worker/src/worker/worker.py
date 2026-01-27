from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .io_utils import atomic_rename, now_ms, write_json
from .queue_paths import QueuePaths, default_queue_paths


REQUIRED_META_FIELDS = [
    "event_id",
    "camera_id",
    "event_start_ts_ms",
    "event_end_ts_ms",
    "clip_start_ts_ms",
    "clip_end_ts_ms",
]


@dataclass
class WorkerConfig:
    max_attempts: int = 3


def _load_meta(event_dir: Path) -> Dict[str, Any]:
    meta_path = event_dir / "meta.json"
    if not meta_path.exists():
        raise FileNotFoundError("meta.json missing")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    for k in REQUIRED_META_FIELDS:
        if k not in meta:
            raise ValueError(f"meta.json missing field: {k}")

    if not (event_dir / "clip.mp4").exists():
        raise FileNotFoundError("clip.mp4 missing")

    return meta


def _read_queue_state(event_dir: Path) -> Dict[str, Any]:
    p = event_dir / "queue.json"
    if not p.exists():
        return {"attempts": 0, "status": "pending"}
    return json.loads(p.read_text(encoding="utf-8"))


def _write_queue_state(event_dir: Path, state: Dict[str, Any]) -> None:
    state = dict(state)
    state["updated_at_ms"] = now_ms()
    write_json(event_dir / "queue.json", state)


def _pick_one_pending(queue: QueuePaths) -> Optional[Path]:
    items = sorted([p for p in queue.pending.iterdir() if p.is_dir()])
    return items[0] if items else None


def run_once(
    queue: Optional[QueuePaths] = None,
    cfg: Optional[WorkerConfig] = None,
) -> Tuple[bool, Optional[str]]:
    queue = queue or default_queue_paths()
    cfg = cfg or WorkerConfig()
    queue.ensure()

    pending = _pick_one_pending(queue)
    if pending is None:
        return False, None

    event_id = pending.name
    processing = queue.processing / event_id
    atomic_rename(pending, processing)

    state = _read_queue_state(processing)
    attempts = int(state.get("attempts", 0))

    try:
        _write_queue_state(processing, {"status": "processing", "attempts": attempts})
        _load_meta(processing)

        # move first
        done_dir = queue.done / event_id
        atomic_rename(processing, done_dir)

        # finalize state in done/
        _write_queue_state(done_dir, {"status": "done", "attempts": attempts})
        return True, event_id

    except Exception as e:
        attempts += 1

        # Non-retryable: schema/validation errors should not be retried
        if isinstance(e, ValueError):
            attempts = cfg.max_attempts
        fail_state = {
            "status": "failed",
            "attempts": attempts,
            "last_error": f"{type(e).__name__}: {e}",
        }
        _write_queue_state(processing, fail_state)

        if attempts < cfg.max_attempts:
            atomic_rename(processing, queue.pending / event_id)
        else:
            atomic_rename(processing, queue.failed / event_id)

        return True, event_id
