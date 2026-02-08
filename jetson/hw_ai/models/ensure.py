from __future__ import annotations

import os
import shutil
import urllib.request
from pathlib import Path


def _edge_root() -> Path:
    # edge/hw_ai/models/ensure.py -> edge/
    return Path(__file__).resolve().parents[3]


def _mkdir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


def download_file(url: str, dst: Path, *, timeout_sec: int = 30) -> None:
    dst = Path(dst)
    _mkdir(dst.parent)

    tmp = dst.with_suffix(dst.suffix + ".part")
    if tmp.exists():
        try:
            tmp.unlink()
        except Exception:
            pass

    print(f"[ensure] download: {url}", flush=True)
    print(f"[ensure]   -> {dst}", flush=True)

    req = urllib.request.Request(url, headers={"User-Agent": "edge-hw-ai/1.0"})
    with urllib.request.urlopen(req, timeout=timeout_sec) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)

    tmp.replace(dst)


def ensure_yolo_weights(weights: str) -> str:
    """
    - If 'weights' is a bare filename like 'yolov8n.pt', rewrite to edge/models/yolo/<weights>
    - If file missing, download it.
    """
    edge_root = _edge_root()
    models_dir = _mkdir(edge_root / "models" / "yolo")

    w = (weights or "").strip() or "yolov8n.pt"

    # bare filename -> managed local path
    if "/" not in w and "\\" not in w:
        w = str(models_dir / w)

    p = Path(w)
    if p.exists():
        return str(p)

    # Default: download official yolov8n.pt (Ultralytics assets)
    url = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt"

    try:
        download_file(url, p)
        return str(p)
    except Exception as e:
        raise RuntimeError(
            f"YOLO weights not found: {p}\n"
            f"Auto-download failed: {e}\n"
            f"Fix: place the weights file at that path (or set cfg.weights to an existing file).\n"
            f"Expected (default): edge/models/yolo/yolov8n.pt"
        ) from e


def configure_open_clip_cache() -> None:
    """
    Force caches into edge/models/open_clip_cache.
    open_clip may use HF/torch caches internally.
    """
    edge_root = _edge_root()
    cache_dir = _mkdir(edge_root / "models" / "open_clip_cache")

    os.environ.setdefault("HF_HOME", str(cache_dir / "hf"))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(cache_dir / "hf" / "hub"))
    os.environ.setdefault("TORCH_HOME", str(cache_dir / "torch"))
    os.environ.setdefault("XDG_CACHE_HOME", str(cache_dir))
    os.environ.setdefault("OPEN_CLIP_CACHE_DIR", str(cache_dir / "open_clip"))
