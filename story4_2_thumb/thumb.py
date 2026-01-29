from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, Tuple

import cv2


@dataclass(frozen=True)
class ThumbResult:
    ok: bool
    thumb_path: Path
    method: str
    offset_ms: int
    error: Optional[str] = None


# -------------------------
# meta loading (versioned)
# -------------------------
def _read_meta_file(meta_path: Path) -> dict:
    try:
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
    except Exception as e:
        raise ValueError(f"failed to read meta.json: {e}") from e

    if not isinstance(meta, dict):
        raise ValueError("meta.json must be an object")
    return meta


def _load_meta_v1(meta: dict) -> dict:
    if meta.get("schema_version") != "v1":
        raise ValueError(f"meta schema_version must be 'v1' (got {meta.get('schema_version')!r})")
    return meta


_LOADER_BY_VERSION = {
    "v1": _load_meta_v1,
}


def load_meta(meta_path: Path) -> dict:
    """
    Version-dispatch meta loader.
    - Default schema_version is treated as 'v1' for backward compatibility.
    """
    meta = _read_meta_file(meta_path)
    ver = meta.get("schema_version") or "v1"

    loader = _LOADER_BY_VERSION.get(ver)
    if loader is None:
        raise NotImplementedError(f"unsupported schema_version={ver!r}")
    return loader(meta)


def _compute_offsets_ms(meta: dict) -> Tuple[int, int, int]:
    # required fields (support SSOT v1)
    # Legacy expects clip_start_ts_ms/clip_end_ts_ms (epoch ms).
    # SSOT v1 provides clip_src_start_msec/clip_src_end_msec (source timeline msec).
    if "clip_start_ts_ms" in meta and "clip_end_ts_ms" in meta and "event_start_ts_ms" in meta:
        clip_start = int(meta["clip_start_ts_ms"])
        clip_end = int(meta["clip_end_ts_ms"])
        event_start = int(meta["event_start_ts_ms"])
        clip_dur = clip_end - clip_start
        if clip_dur <= 0:
            raise ValueError(f"invalid clip range: clip_end_ts_ms({clip_end}) <= clip_start_ts_ms({clip_start})")
        target = event_start - clip_start
        if target < 0:
            target = 0
        if target > clip_dur:
            target = clip_dur
        center = clip_dur // 2
        return clip_dur, target, center

    # SSOT v1 fallback: use source-timeline window
    for k in ("clip_src_start_msec", "clip_src_end_msec"):
        if k not in meta:
            raise ValueError(f"meta missing required field: {k}")
    clip_start = int(meta["clip_src_start_msec"])
    clip_end = int(meta["clip_src_end_msec"])
    if clip_end <= clip_start:
        raise ValueError(f"invalid clip range: clip_src_end_msec({clip_end}) <= clip_src_start_msec({clip_start})")
    clip_dur = clip_end - clip_start
    center = clip_dur // 2
    # target: just take center (event epoch vs source timeline not comparable here)
    target = center
    return clip_dur, target, center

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


# -------------------------
# frame reading helpers
# -------------------------
def _try_seek_by_msec(cap: cv2.VideoCapture, offset_ms: int) -> Optional[Any]:
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, float(offset_ms))
    except Exception:
        return None

    ok, frame = cap.read()
    if ok and frame is not None:
        return frame
    return None


def _try_seek_by_frame_idx(cap: cv2.VideoCapture, offset_ms: int, fps: float) -> Optional[Any]:
    target_idx = int((offset_ms / 1000.0) * fps)
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, float(target_idx))
    except Exception:
        return None

    ok, frame = cap.read()
    if ok and frame is not None:
        return frame
    return None


def _try_sequential_grab(cap: cv2.VideoCapture, offset_ms: int, fps: float) -> Optional[Any]:
    # Reset to start and grab frames until target
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0.0)
    except Exception:
        return None

    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    target_idx = int((offset_ms / 1000.0) * fps)
    if total > 0:
        target_idx = max(0, min(target_idx, total - 1))
    else:
        target_idx = max(0, target_idx)

    for _ in range(target_idx):
        if not cap.grab():
            break

    ok, frame = cap.read()
    if ok and frame is not None:
        return frame
    return None


def _read_frame_at_msec(cap: cv2.VideoCapture, offset_ms: int) -> Optional[Any]:
    """
    Read a frame near offset_ms using multiple strategies:
      1) seek by msec (fast, but codec-dependent)
      2) seek by frame index using FPS
      3) sequential grab as a robust fallback
    """
    frame = _try_seek_by_msec(cap, offset_ms)
    if frame is not None:
        return frame

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps and fps > 0:
        frame = _try_seek_by_frame_idx(cap, offset_ms, float(fps))
        if frame is not None:
            return frame

        frame = _try_sequential_grab(cap, offset_ms, float(fps))
        if frame is not None:
            return frame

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
        meta = load_meta(meta_path)
        _, target_ms, center_ms = _compute_offsets_ms(meta)
        # clamp negative offsets (SSOT v1 may have -1 when source msec is unavailable)
        if target_ms < 0:
            target_ms = 0
        if center_ms < 0:
            center_ms = 0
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

        ok = cv2.imwrite(str(thumb_path), frame)
        if not ok or not thumb_path.exists() or thumb_path.stat().st_size <= 0:
            return ThumbResult(False, thumb_path, method, chosen, "failed to write thumb.jpg")

        return ThumbResult(True, thumb_path, method, chosen)
    finally:
        cap.release()