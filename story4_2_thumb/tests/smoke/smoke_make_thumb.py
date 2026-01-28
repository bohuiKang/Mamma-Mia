from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from story4_2_thumb.thumb import make_thumb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--event_dir", required=True)
    args = ap.parse_args()

    res = make_thumb(args.event_dir, overwrite=True)
    assert res.ok, f"thumb generation failed: {res.error}"

    assert res.thumb_path.exists(), "thumb.jpg not found"
    img = cv2.imread(str(res.thumb_path))
    assert img is not None, "failed to load thumb.jpg"
    h, w = img.shape[:2]
    assert h > 0 and w > 0, f"invalid image shape: {img.shape}"

    size = res.thumb_path.stat().st_size
    assert size > 0, "thumb.jpg size is zero"

    print(f"[SMOKE OK] {res.thumb_path} shape={img.shape} size={size}B method={res.method} offset_ms={res.offset_ms}")


if __name__ == "__main__":
    main()
