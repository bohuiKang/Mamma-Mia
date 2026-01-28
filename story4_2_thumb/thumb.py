from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

import cv2


@dataclass(frozen=True)
class ThumbResult:
    ok: bool
    thumb_path: Path
    method: str
    offset_ms: int
    error: Optional[str] = None


def _load_meta_v1(meta_path: Path) -> dict:
    try:
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
    except Exception as e:
        raise ValueError(f"failed to read meta.json: {e}") from e

    if not isinstance(meta, dict):
        raise ValueError("meta.json must be an object")
    if meta.get("schema_version") != "v1":
        raise ValueError(f"meta schema_version must be 'v1' (got {meta.get('schema_version')!r})")
    return meta


def _compute_offsets_ms(meta: dict) -> Tuple[int, int, int]:
    # required fields
    for k in ("clip_start_ts_ms", "clip_end_ts_ms", "event_start_ts_ms"):
        if k not in meta:
            raise ValueError(f"meta missing required field: {k}")

    clip_start = int(meta["clip_start_ts_ms"])
    clip_end = int(meta["clip_end_ts_ms"])
    event_start = int(meta["event_start_ts_ms"])

    if clip_end <= clip_start:
        raise ValueError(f"invalid clip range: clip_end_ts_ms({clip_end}) <= clip_start_ts_ms({clip_start})")

    clip_dur = clip_end - clip_start
    target = event_start - clip_start
    # clamp into [0, clip_dur]
    if target < 0:
        target = 0
    if target > clip_dur:
        target = clip_dur

    center = clip_dur // 2
    return clip_dur, target, center


def _read_frame_at_msec(cap: cv2.VideoCapture, offset_ms: int) -> Optional[any]:
    # 1) Try seeking by msec
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, float(offset_ms))
    except Exception:
        pass
    ok, frame = cap.read()
    if ok and frame is not None:
        return frame

    # 2) Try seeking by frame index if fps is available
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps and fps > 0:
        target_idx = int((offset_ms / 1000.0) * fps)

        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES, float(target_idx))
        except Exception:
            target_idx = None

        if target_idx is not None:
            ok2, frame2 = cap.read()
            if ok2 and frame2 is not None:
                return frame2

        # 3) Fallback: sequential skip (robust on Windows codecs)
        # Reset to start and grab frames until target
        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0.0)
        except Exception:
            return None

        # Use CAP_PROP_FRAME_COUNT when available to clamp
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total > 0:
            target_idx = max(0, min(int((offset_ms / 1000.0) * fps), total - 1))
        else:
            target_idx = max(0, int((offset_ms / 1000.0) * fps))

        # Grab (decode-lite) to advance; then read
        for _ in range(target_idx):
            if not cap.grab():
                break
        ok3, frame3 = cap.read()
        if ok3 and frame3 is not None:
            return frame3

    return None

    ok, frame = cap.read()
    if ok and frame is not None:
        return frame

    # Fallback: try by frame index if fps is available
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps and fps > 0:
        frame_idx = int((offset_ms / 1000.0) * fps)
        try:
            cap.set(cv2.CAP_PROP_POS_FRAMES, float(frame_idx))
        except Exception:
            return None
        ok2, frame2 = cap.read()
        if ok2 and frame2 is not None:
            return frame2

    return None


def make_thumb(event_dir: str | Path, overwrite: bool = True) -> ThumbResult:
    event_dir = Path(event_dir)
    if not event_dir.exists() or not event_dir.is_dir():
        return ThumbResult(False, event_dir / "thumb.jpg", "none", 0, "event_dir not found or not a directory")

    clip_path = event_dir / "clip.mp4"
    meta_path = event_dir / "meta.json"
    thumb_path = event_dir / "thumb.jpg"

    if not clip_path.exists():
        return ThumbResult(False, thumb_path, "none", 0, "clip.mp4 not found")
    if not meta_path.exists():
        return ThumbResult(False, thumb_path, "none", 0, "meta.json not found")

    if thumb_path.exists() and not overwrite:
        return ThumbResult(True, thumb_path, "existing", 0)

    try:
        meta = _load_meta_v1(meta_path)
        clip_dur, target_ms, center_ms = _compute_offsets_ms(meta)
    except Exception as e:
        return ThumbResult(False, thumb_path, "none", 0, str(e))

    cap = cv2.VideoCapture(str(clip_path))
    if not cap.isOpened():
        return ThumbResult(False, thumb_path, "none", 0, "failed to open clip.mp4")

    try:
        # 1) event_start 가까운 프레임
        frame = _read_frame_at_msec(cap, target_ms)
        method = "event_start"
        chosen = target_ms

        # 2) 실패 시 중앙 프레임
        if frame is None:
            frame = _read_frame_at_msec(cap, center_ms)
            method = "center"
            chosen = center_ms

        if frame is None:
            return ThumbResult(False, thumb_path, method, chosen, "failed to decode frame")

        # save jpg
        ok = cv2.imwrite(str(thumb_path), frame)
        if not ok or not thumb_path.exists() or thumb_path.stat().st_size <= 0:
            return ThumbResult(False, thumb_path, method, chosen, "failed to write thumb.jpg")

        return ThumbResult(True, thumb_path, method, chosen)
    finally:
        cap.release()
