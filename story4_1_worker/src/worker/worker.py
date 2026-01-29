from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .io_utils import atomic_rename, now_ms, write_json
from .queue_paths import QueuePaths, default_queue_paths

# =========================
# SSOT v1 meta contract
# =========================
REQUIRED_META_FIELDS = [
    "schema_version",
    "search_id",
    "priority",
    "event_id",
    "track_id",
    "camera_id",
    "ingest_ts_ms",
    "event_start_ts_ms",
    "event_end_ts_ms",
    "storage_type",
    "video_ref",
    "clip_src_start_msec",
    "clip_src_end_msec",
]


@dataclass
class WorkerConfig:
    max_attempts: int = 3
    stale_processing_ms: int = 10 * 60 * 1000  # 10 minutes


def _load_meta(event_dir: Path) -> Dict[str, Any]:
    meta_path = event_dir / "meta.json"
    if not meta_path.exists():
        raise FileNotFoundError("meta.json missing")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    for k in REQUIRED_META_FIELDS:
        if k not in meta:
            raise ValueError(f"meta.json missing field: {k}")

    # NOTE: 현재 워커는 clip 기반 처리(legacy/현 파이프라인) 가정.
    # priority=1 thumb-only를 도입하면 여기 정책을 완화해야 함.
    prio = int(meta.get('priority', 1) or 1)
    if prio == 2:
        if not (event_dir / 'clip.mp4').exists():
            raise FileNotFoundError('clip.mp4 missing (priority=2)')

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
    """
    FIFO pick by enqueued_at_ms (queue.json).
    Fallback to directory mtime when queue.json is missing.
    """
    items = [p for p in queue.pending.iterdir() if p.is_dir()]
    if not items:
        return None

    def key(p: Path) -> int:
        st = _read_queue_state(p)
        v = st.get("enqueued_at_ms")
        if isinstance(v, int):
            return v
        return int(p.stat().st_mtime * 1000)

    return min(items, key=key)


def reap_processing(queue: QueuePaths, cfg: WorkerConfig) -> int:
    """
    Reap stale items left in processing due to crash/kill.
    If processing_started_at_ms is too old, requeue (or fail if attempts exceeded).
    """
    now = now_ms()
    cnt = 0

    for p in [x for x in queue.processing.iterdir() if x.is_dir()]:
        st = _read_queue_state(p)
        if st.get("status") != "processing":
            continue

        started = st.get("processing_started_at_ms")
        if not isinstance(started, int):
            started = int(p.stat().st_mtime * 1000)

        if (now - started) <= int(cfg.stale_processing_ms):
            continue

        event_id = p.name
        attempts = int(st.get("attempts", 0)) + 1

        st2 = {
            "status": "failed_stale",
            "attempts": attempts,
            "last_error": "stale processing timeout",
        }
        _write_queue_state(p, st2)

        if attempts < cfg.max_attempts:
            atomic_rename(p, queue.pending / event_id)
        else:
            atomic_rename(p, queue.failed / event_id)

        cnt += 1

    return cnt


def run_once(
    queue: Optional[QueuePaths] = None,
    cfg: Optional[WorkerConfig] = None,
) -> Tuple[bool, Optional[str]]:
    queue = queue or default_queue_paths()
    cfg = cfg or WorkerConfig()
    queue.ensure()

    reap_processing(queue, cfg)

    pending = _pick_one_pending(queue)
    if pending is None:
        return False, None

    event_id = pending.name
    processing = queue.processing / event_id
    atomic_rename(pending, processing)

    state = _read_queue_state(processing)
    attempts = int(state.get("attempts", 0))

    try:
        _write_queue_state(
            processing,
            {
                "status": "processing",
                "attempts": attempts,
                "processing_started_at_ms": now_ms(),
            },
        )

        _load_meta(processing)

        # move first
        done_dir = queue.done / event_id
        atomic_rename(processing, done_dir)

        # prepare final state (merge once)
        st_final = _read_queue_state(done_dir)

        # story4-3: thumb generation (non-fatal)
        try:
            from story4_2_thumb.thumb import make_thumb

            make_thumb(done_dir, overwrite=True)
            st_final["thumb_ok"] = True
            st_final.pop("thumb_error", None)
        except Exception as te:
            print(f"[WARN] thumb generation failed (non-fatal): {type(te).__name__}: {te}")
            st_final["thumb_ok"] = False
            st_final["thumb_error"] = f"{type(te).__name__}: {te}"

        # finalize state in done/
        st_final["status"] = "done"
        st_final["attempts"] = attempts
        _write_queue_state(done_dir, st_final)

        return True, event_id

    except Exception as e:
        attempts += 1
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