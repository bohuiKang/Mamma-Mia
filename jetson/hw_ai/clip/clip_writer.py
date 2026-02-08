from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, List

import json
import time
import cv2
import numpy as np

import subprocess

from hw_ai.clip.ring_buffer import FrameItem


def normalize_meta_for_central(meta: dict) -> dict:
    """
    Central meta contract (SSOT):
      - bbox: [x1, y1, x2, y2]
      - edge_score
      - complete
    """
    out = dict(meta)  # shallow copy

    if "bbox" not in out:
        if all(k in out for k in ("x1", "y1", "x2", "y2")):
            out["bbox"] = [
                float(out.get("x1") or 0.0),
                float(out.get("y1") or 0.0),
                float(out.get("x2") or 0.0),
                float(out.get("y2") or 0.0),
            ]
        else:
            out["bbox"] = [0.0, 0.0, 0.0, 0.0]

    if "edge_score" not in out:
        out["edge_score"] = float(out.get("score") or 0.0)

    if "complete" not in out:
        out["complete"] = True

    for k in ("x1", "y1", "x2", "y2", "score"):
        out.pop(k, None)

    return out


def _to_msec(it: FrameItem, fallback_fps: float) -> int:
    """
    Prefer src_pos_msec if valid.
    Fallback to frames/fps -> msec.
    Return -1 if not available.
    """
    msec = int(getattr(it, "src_pos_msec", -1) or -1)
    if msec > 0:
        return msec

    posf = int(getattr(it, "src_pos_frames", -1) or -1)
    if posf >= 0 and fallback_fps and fallback_fps > 0:
        return int((posf * 1000.0) / float(fallback_fps))

    return -1


def _rebuild_clip_with_ffmpeg(
    *,
    source_path: str,
    out_path: str,
    start_msec: int,
    end_msec: int,
    fps: float,
) -> bool:
    """
    Rebuild clip from the original source video using ffmpeg.
    This bypasses sparse/unstable FrameItem sampling and fixes 'repeat/jerky' playback
    when src_pos_msec resets occur in the jsonl.
    """
    try:
        if not source_path or start_msec < 0 or end_msec < 0 or end_msec <= start_msec:
            return False

        start_sec = float(start_msec) / 1000.0
        dur_sec = float(end_msec - start_msec) / 1000.0

        fps_i = int(round(float(fps))) if fps and fps > 0 else 10
        if fps_i < 2:
            fps_i = 10

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_sec:.3f}",
            "-i", source_path,
            "-t", f"{dur_sec:.3f}",
            "-an",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-tune", "zerolatency",
            "-pix_fmt", "yuv420p",
            "-r", str(fps_i),
            out_path,
        ]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if r.returncode != 0:
            msg = (r.stderr or "").splitlines()[-10:]
            print("[clip/ffmpeg] rebuild failed:", "\n".join(msg), flush=True)
            return False

        print(f"[clip/ffmpeg] rebuilt clip from source: ss={start_sec:.3f}s t={dur_sec:.3f}s fps={fps_i}", flush=True)
        return True
    except Exception as e:
        print(f"[clip/ffmpeg] exception: {e}", flush=True)
        return False


@dataclass
class ClipMeta:
    # ids
    event_id: str
    track_id: int
    cctv_id: str

    # pipeline time (wall-clock epoch ms) - informational (legacy fields kept)
    start_ts_ms: int
    end_ts_ms: int
    pre_ms: int
    post_ms: int

    reason: str
    frames_seen: int

    # bbox (legacy: xyxy in pixel space)
    x1: float
    y1: float
    x2: float
    y2: float
    score: float
    cls: int

    # source info
    source_path: str
    source_native_fps: float

    # debug ids
    source_start_frame_id: int = -1
    source_end_frame_id: int = -1
    source_window_start_frame_id: int = -1
    source_window_end_frame_id: int = -1

    # rebuild key (msec in source timeline)
    source_window_start_msec: int = -1
    source_window_end_msec: int = -1

    # optional debug
    source_window_start_pos_frames: int = -1
    source_window_end_pos_frames: int = -1

    # story 3-3 (text matching) - optional (legacy kept)
    raw_text: str = ""
    text_filter_enabled: bool = False
    text_raw: float = 0.0
    text_ema: float = 0.0
    text_hit: int = 0
    text_passed: bool = False

    def __post_init__(self) -> None:
        # Backfill SSOT fields from legacy xyxy/score if not provided.
        if self.bbox is None:
            self.bbox = [float(self.x1), float(self.y1), float(self.x2), float(self.y2)]
        if self.edge_score is None:
            self.edge_score = float(self.score)
        if self.complete is None:
            self.complete = True

    # ===== SSOT meta v1 (new fields) =====
    bbox: List[float] = None
    edge_score: float = 0.0
    complete: bool = True
    schema_version: str = "v1"

    search_id: str = "search-unknown"
    priority: int = 1

    ingest_ts_ms: int = -1
    event_start_ts_ms: int = -1
    event_end_ts_ms: int = -1

    # clip window in *source timeline* (msec)
    clip_start_time: int = -1
    clip_end_time: int = -1
    duration_sec: Optional[float] = None

    storage_type: str = "filesystem"
    image_path: str = ""
    video_path: str = ""
    meta_path: str = ""

    bbox_format: str = "xyxy_px"
    bbox_norm: str = "none"


@dataclass
class ClipConfig:
    out_dir: str = "outputs/events"
    pre_ms: int = 5000
    post_ms: int = 5000
    fourcc: str = "avc1"
    fps: float = 10.0  # fallback only (used when we cannot infer)
    save_meta: bool = True


class EventClipSession:
    """
    Fix "fast playback" by writing the mp4 with fps inferred from source timeline
    (src_pos_msec or src_pos_frames/native_fps), not a fixed cfg.fps.

    - We buffer frames until we have enough timestamp span to estimate fps.
    - Once estimated, we open VideoWriter with that fps and flush the buffered frames.
    """

    def __init__(self, cfg: ClipConfig, meta: ClipMeta):
        self.cfg = cfg
        self.meta = meta

        self.dir = Path(cfg.out_dir) / meta.event_id
        self.dir.mkdir(parents=True, exist_ok=True)

        self.mp4_path = self.dir / "clip.mp4"
        self.meta_path = self.dir / "meta.json"

        self._vw: Optional[cv2.VideoWriter] = None
        self._opened = False

        # buffer until fps is inferred
        self._pending: List[FrameItem] = []
        self._writer_fps: Optional[float] = None

        self._first_frame_id: Optional[int] = None
        self._last_frame_id: Optional[int] = None

        self._first_msec: Optional[int] = None
        self._last_msec: Optional[int] = None

        self._first_pos_frames: Optional[int] = None
        self._last_pos_frames: Optional[int] = None

        # detect non-monotonic source timeline (src_pos_msec resets)
        self._last_seen_msec: Optional[int] = None
        self._non_monotonic: bool = False

    def _infer_fps(self) -> Optional[float]:
        if len(self._pending) < 2:
            return None

        a = self._pending[0]
        b = self._pending[-1]

        am = _to_msec(a, float(self.meta.source_native_fps or 0.0))
        bm = _to_msec(b, float(self.meta.source_native_fps or 0.0))

        if am >= 0 and bm > am:
            dt = (bm - am) / 1000.0
            n = len(self._pending)
            fps = (n - 1) / dt
            # Guard: avoid locking writer with tiny sample / sparse timeline
            if (n >= 10) and (dt >= 1.0) and (2.0 <= fps <= 240.0):
                # DEBUG (no behavior change)
                print(
                    f"[clip/infer_fps] n={n} am={am} bm={bm} dt={dt:.3f}s -> fps={fps:.3f}",
                    flush=True,
                )
                return float(fps)

        return None

    def _ensure_writer(self, frame_bgr: np.ndarray):
        if self._opened:
            return
        h, w = frame_bgr.shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*self.cfg.fourcc)

        fps = float(self._writer_fps or 0.0)
        if fps <= 0:
            fps = float(self.cfg.fps)

        # DEBUG (no behavior change)
        print(
            f"[clip/open_writer] writer_fps={self._writer_fps} cfg_fps={self.cfg.fps} chosen_fps={fps}",
            flush=True,
        )

        # Prefer GStreamer (software x264enc) to avoid v4l2m2m device issues.
        # Fallback to the original FFmpeg path if GStreamer open fails.
        # Prefer GStreamer (software x264enc) to avoid v4l2m2m device issues.
        # Fallback to the original FFmpeg path if GStreamer open fails.
        try:
            fps_i = max(2, int(round(float(fps))) if fps and fps > 0 else int(round(float(self.cfg.fps))))

            # DEBUG (no behavior change)
            print(f"[clip/open_writer] gstreamer fps_i={fps_i}", flush=True)

            gst = (
                "appsrc is-live=true format=time ! "
                f"video/x-raw,format=BGR,width={w},height={h},framerate={fps_i}/1 ! "
                "videoconvert ! "
                "x264enc speed-preset=veryfast tune=zerolatency bitrate=2000 key-int-max=30 ! "
                "h264parse ! mp4mux ! "
                f"filesink location={self.mp4_path.as_posix()}"
            )
            self._vw = cv2.VideoWriter(gst, cv2.CAP_GSTREAMER, 0, float(fps_i), (w, h), True)
        except Exception:
            self._vw = None

        if self._vw is None or not self._vw.isOpened():
            fourcc = cv2.VideoWriter_fourcc(*self.cfg.fourcc)
            self._vw = cv2.VideoWriter(str(self.mp4_path), fourcc, fps, (w, h))

        if not self._vw.isOpened():
            raise RuntimeError(f"VideoWriter open failed: {self.mp4_path}")
        self._opened = True

    def _write_one(self, it: FrameItem) -> None:
        if self._first_frame_id is None:
            self._first_frame_id = int(it.frame_id)
        self._last_frame_id = int(it.frame_id)

        pf = int(getattr(it, "src_pos_frames", -1) or -1)
        if self._first_pos_frames is None and pf >= 0:
            self._first_pos_frames = pf
        if pf >= 0:
            self._last_pos_frames = pf

        msec = _to_msec(it, fallback_fps=float(self.meta.source_native_fps or 0.0))
        # detect timeline reset
        if msec >= 0:
            if self._last_seen_msec is not None and msec < int(self._last_seen_msec):
                self._non_monotonic = True
            self._last_seen_msec = int(msec)
        if msec >= 0:
            if self._first_msec is None:
                self._first_msec = msec
                self._last_msec = msec
            else:
                self._first_msec = min(self._first_msec, msec)
                self._last_msec = max(self._last_msec, msec)

        self._ensure_writer(it.frame_bgr)
        self._vw.write(it.frame_bgr)

    def write_frames(self, items: List[FrameItem]) -> None:
        if not items:
            return

        if not self._opened:
            self._pending.extend(items)

            fps = self._infer_fps()
            if fps is None:
                return

            self._writer_fps = fps
            self._ensure_writer(self._pending[0].frame_bgr)

            for it in self._pending:
                self._write_one(it)
            self._pending.clear()
            return

        for it in items:
            self._write_one(it)

    def close(self) -> None:
        # never opened -> open with best-effort fps and flush pending
        if self._pending and not self._opened:
            self._writer_fps = self._infer_fps() or float(self.cfg.fps)
            self._ensure_writer(self._pending[0].frame_bgr)
            for it in self._pending:
                self._write_one(it)
            self._pending.clear()

        if self._vw is not None:
            self._vw.release()

        if self._first_frame_id is not None:
            self.meta.source_window_start_frame_id = int(self._first_frame_id)
        if self._last_frame_id is not None:
            self.meta.source_window_end_frame_id = int(self._last_frame_id)

        if self._first_msec is not None:
            self.meta.source_window_start_msec = int(self._first_msec)
        if self._last_msec is not None:
            self.meta.source_window_end_msec = int(self._last_msec)


        # If the source timeline was non-monotonic (src_pos_msec reset), rebuild clip from source video.
        if self._non_monotonic:
            _rebuild_clip_with_ffmpeg(
                source_path=str(self.meta.source_path),
                out_path=str(self.mp4_path),
                start_msec=int(self.meta.source_window_start_msec),
                end_msec=int(self.meta.source_window_end_msec),
                fps=float(self.cfg.fps),
            )

        if self._first_pos_frames is not None:
            self.meta.source_window_start_pos_frames = int(self._first_pos_frames)
        if self._last_pos_frames is not None:
            self.meta.source_window_end_pos_frames = int(self._last_pos_frames)

        self.meta.schema_version = "v1"

        if self.meta.ingest_ts_ms < 0:
            self.meta.ingest_ts_ms = int(time.time() * 1000)

        if int(self.meta.event_start_ts_ms) < 0:
            self.meta.event_start_ts_ms = int(self.meta.start_ts_ms)
        if int(self.meta.event_end_ts_ms) < 0:
            self.meta.event_end_ts_ms = int(self.meta.end_ts_ms)

        self.meta.clip_start_time = int(self.meta.source_window_start_msec)
        self.meta.clip_end_time = int(self.meta.source_window_end_msec)

        if (
            self.meta.clip_start_time >= 0
            and self.meta.clip_end_time >= 0
            and self.meta.clip_end_time < self.meta.clip_start_time
        ):
            self.meta.clip_start_time, self.meta.clip_end_time = self.meta.clip_end_time, self.meta.clip_start_time

        cs = int(self.meta.clip_start_time or -1)
        ce = int(self.meta.clip_end_time or -1)
        if cs >= 0 and ce >= 0 and ce >= cs:
            self.meta.duration_sec = float(ce - cs) / 1000.0
        else:
            self.meta.duration_sec = None

        if self.meta.storage_type == "filesystem":
            if not self.meta.video_path:
                self.meta.video_path = self.mp4_path.as_posix()

        if self.cfg.save_meta:
            meta = asdict(self.meta)
            meta = normalize_meta_for_central(meta)


            # TEMP WORKAROUND (consumer bug): some consumers treat *_ts_ms as epoch seconds.
            # Swap: keep real epoch ms in *_ts_epoch_ms, and put seconds into *_ts_ms to avoid 1970 display.
            for k in ("start_ts_ms", "end_ts_ms", "event_start_ts_ms", "event_end_ts_ms", "ingest_ts_ms"):
                v = meta.get(k, None)
                if isinstance(v, (int, float)):
                    meta[k.replace("_ts_ms", "_ts_epoch_ms")] = int(v)  # preserve real epoch ms
                    meta[k] = int(v) // 1000  # overwrite with epoch seconds for buggy consumers

            if not meta.get("cctv_id"):
                raise ValueError("meta.json missing required field: cctv_id")

            with open(self.meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)

            try:
                from hw_ai.thumb.auto_make_thumb import try_make_thumb_and_patch_meta
                try_make_thumb_and_patch_meta(str(self.dir))
            except Exception:
                pass


class EventClipWriter:
    def __init__(self, cfg: ClipConfig):
        self.cfg = cfg
        self.active: dict[str, EventClipSession] = {}

    def on_start(self, meta: ClipMeta, pre_frames: List[FrameItem]) -> None:
        sess = EventClipSession(self.cfg, meta)
        sess.write_frames(pre_frames)
        self.active[meta.event_id] = sess

    def on_frame(self, event_id: str, item: FrameItem) -> None:
        sess = self.active.get(event_id)
        if sess is None:
            return
        sess.write_frames([item])

    def on_end(self, event_id: str, post_frames: List[FrameItem]) -> None:
        sess = self.active.get(event_id)
        if sess is None:
            return
        sess.write_frames(post_frames)
        sess.close()
        self.active.pop(event_id, None)
