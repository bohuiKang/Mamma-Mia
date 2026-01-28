from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .io_utils import atomic_rename, copytree_overwrite, now_ms, write_json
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
    exists: str = "return",  # return | overwrite_pending | error
) -> Path:
    """
    Enqueue an event package directory into pending queue.

    - mode:
        - "copy": copy event_dir -> pending/<event_id>
        - "move": move event_dir -> pending/<event_id> (atomic rename)
    - exists:
        - "return": idempotent; if pending/<event_id> exists, return it without changes.
        - "overwrite_pending": if pending/<event_id> exists, overwrite its contents (pending only).
        - "error": raise FileExistsError if dst exists.

    Notes:
    - If you need to enqueue updated contents, prefer generating a new event_id.
      overwrite_pending is provided for controlled cases where update-in-place is desired.
    """
    queue = queue or default_queue_paths()
    queue.ensure()

    event_dir = Path(event_dir)
    if not event_dir.exists():
        raise FileNotFoundError(f"event_dir not found: {event_dir}")

    event_id = _read_event_id(event_dir)
    dst = queue.pending / event_id

    if dst.exists():
        if exists == "return":
            return dst  # idempotent
        if exists == "error":
            raise FileExistsError(f"queue item already exists: {dst}")
        if exists != "overwrite_pending":
            raise ValueError(f"unknown exists policy: {exists}")

        # overwrite_pending: only safe while item is still in pending.
        # (processing/done/failed are separate dirs by design)
        if not dst.is_dir():
            raise FileExistsError(f"dst exists but is not a directory: {dst}")

        copytree_overwrite(event_dir, dst)
        # keep enqueued_at_ms stable if already present; update metadata only.
        state_path = dst / "queue.json"
        if state_path.exists():
            st = json.loads(state_path.read_text(encoding="utf-8"))
            enq = st.get("enqueued_at_ms")
            if not isinstance(enq, int):
                enq = now_ms()
        else:
            enq = now_ms()

        write_json(
            state_path,
            {
                "status": "pending",
                "attempts": int(st.get("attempts", 0)) if state_path.exists() else 0,
                "enqueued_at_ms": enq,
                "updated_at_ms": now_ms(),
            },
        )
        return dst

    # create new queue item
    if mode == "copy":
        copytree_overwrite(event_dir, dst)
    elif mode == "move":
        atomic_rename(event_dir, dst)
    else:
        raise ValueError(f"unknown mode={mode}")

    # write initial queue state for FIFO + robustness
    write_json(
        dst / "queue.json",
        {
            "status": "pending",
            "attempts": 0,
            "enqueued_at_ms": now_ms(),
            "updated_at_ms": now_ms(),
        },
    )
    return dst