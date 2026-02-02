from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import redis


def _to_str_dict(d: dict[bytes, bytes]) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in d.items():
        out[k.decode("utf-8")] = v.decode("utf-8")
    return out


def _run(cmd: list[str]) -> None:
    print("[RUN]", " ".join(cmd))
    subprocess.check_call(cmd)


def main() -> None:
    ap = argparse.ArgumentParser(description="Local E2E: make package -> ingest redis -> restore")
    ap.add_argument("--uri", default="assets/sample.mp4")
    ap.add_argument("--camera-id", default="cam-smoke")
    ap.add_argument("--trim-sec", type=float, default=0.0)

    ap.add_argument("--redis-host", default="127.0.0.1")
    ap.add_argument("--redis-port", type=int, default=6379)
    ap.add_argument("--redis-user", default=None)
    ap.add_argument("--redis-password", default=None)
    ap.add_argument("--tls", action="store_true")

    ap.add_argument("--ttl-sec", type=int, default=1800)
    ap.add_argument("--stream-key", default="events")
    ap.add_argument("--out-events", default="outputs/events")
    ap.add_argument("--out-central", default="outputs/central_sim")
    args = ap.parse_args()

    # 1) make event package
    _run([
        sys.executable, "tools/local_e2e/make_event_package.py",
        "--uri", args.uri,
        "--out-root", args.out_events,
        "--camera-id", args.camera_id,
        "--trim-sec", str(args.trim_sec),
    ])

    # find latest event dir
    out_root = Path(args.out_events)
    event_dirs = sorted([p for p in out_root.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)
    if not event_dirs:
        raise SystemExit("[ERR] no event dirs created")
    event_dir = event_dirs[0]
    meta = json.loads((event_dir / "meta.json").read_text(encoding="utf-8"))
    event_id = meta["event_id"]

    # 2) ingest to redis (your script)
    _run([
        sys.executable, "edge_ingest/ingest_event_to_redis.py",
        str(event_dir),
        "--redis-host", args.redis_host,
        "--redis-port", str(args.redis_port),
        "--ttl-sec", str(args.ttl_sec),
        "--stream-key", args.stream_key,
    ] + (["--redis-user", args.redis_user] if args.redis_user else [])
      + (["--redis-password", args.redis_password] if args.redis_password else [])
      + (["--tls"] if args.tls else [])
    )

    # 3) restore (central sim)
    r = redis.Redis(
        host=args.redis_host,
        port=args.redis_port,
        username=args.redis_user,
        password=args.redis_password,
        ssl=args.tls,
        decode_responses=False,
        socket_connect_timeout=2.0,
        socket_timeout=5.0,
    )

    k_hash = f"event:{event_id}".encode()
    k_thumb = f"eventbin:{event_id}:thumb".encode()
    k_clip = f"eventbin:{event_id}:clip".encode()

    meta_raw = r.hgetall(k_hash)
    if not meta_raw:
        raise SystemExit(f"[ERR] missing meta hash: event:{event_id}")

    thumb = r.get(k_thumb)
    clip = r.get(k_clip)
    if thumb is None:
        raise SystemExit(f"[ERR] missing thumb bytes: eventbin:{event_id}:thumb")
    if clip is None:
        raise SystemExit(f"[ERR] missing clip bytes: eventbin:{event_id}:clip")

    out_dir = Path(args.out_central) / event_id
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "meta_from_redis.json").write_text(
        json.dumps(_to_str_dict(meta_raw), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (out_dir / "thumb_from_redis.jpg").write_bytes(thumb)
    (out_dir / "clip_from_redis.mp4").write_bytes(clip)

    # 4) quick sanity checks
    src_thumb = (event_dir / "thumb.jpg").stat().st_size
    src_clip = (event_dir / "clip.mp4").stat().st_size
    dst_thumb = (out_dir / "thumb_from_redis.jpg").stat().st_size
    dst_clip = (out_dir / "clip_from_redis.mp4").stat().st_size

    print(f"[OK] E2E done event_id={event_id}")
    print(f"  event_dir={event_dir}")
    print(f"  restored_dir={out_dir}")
    print(f"  thumb bytes: src={src_thumb} dst={dst_thumb}")
    print(f"  clip  bytes: src={src_clip} dst={dst_clip}")


if __name__ == "__main__":
    main()
