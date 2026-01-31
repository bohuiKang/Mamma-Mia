from __future__ import annotations

import argparse
import sys

from story4_2_thumb.thumb import make_thumb


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--event_dir", required=True, help="event directory that contains clip.mp4 and meta.json")
    p.add_argument("--no_overwrite", action="store_true", help="do not overwrite if thumb.jpg already exists")
    args = p.parse_args(argv)

    res = make_thumb(args.event_dir, overwrite=(not args.no_overwrite))
    if res.ok:
        print(f"[OK] thumb: {res.thumb_path} (method={res.method}, offset_ms={res.offset_ms})")
        return 0
    else:
        print(f"[FAIL] thumb: {res.thumb_path} (method={res.method}, offset_ms={res.offset_ms})", file=sys.stderr)
        print(f"  error: {res.error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
