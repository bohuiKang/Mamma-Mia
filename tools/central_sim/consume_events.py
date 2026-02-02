from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import cv2
import numpy as np
import redis


def _b2s(x: bytes | None) -> str | None:
    return None if x is None else x.decode("utf-8")


def _load_meta(r: redis.Redis, event_id: str) -> dict[str, str]:
    raw = r.hgetall(f"event:{event_id}".encode())
    return {k.decode("utf-8"): v.decode("utf-8") for k, v in raw.items()}


def _load_thumb_bytes(r: redis.Redis, event_id: str) -> bytes:
    b = r.get(f"eventbin:{event_id}:thumb".encode())
    if b is None:
        raise RuntimeError(f"missing thumb bytes for {event_id}")
    return b


def _decode_jpg_bytes(b: bytes) -> np.ndarray:
    arr = np.frombuffer(b, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise RuntimeError("failed to decode jpg")
    return img


def _dummy_ai(meta: dict[str, str], thumb_bgr: np.ndarray) -> dict[str, str]:
    # placeholder for 중앙 AI: e.g. CLIP/SigLIP/ReID/VLM
    h, w = thumb_bgr.shape[:2]
    return {
        "ai_ok": "true",
        "thumb_w": str(w),
        "thumb_h": str(h),
        "camera_id": meta.get("camera_id", ""),
        "event_id": meta.get("event_id", ""),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Central consumer smoke: read stream -> fetch meta+thumb -> run AI")
    ap.add_argument("--redis-host", default="127.0.0.1")
    ap.add_argument("--redis-port", type=int, default=6379)
    ap.add_argument("--redis-user", default=None)
    ap.add_argument("--redis-password", default=None)
    ap.add_argument("--tls", action="store_true")

    ap.add_argument("--stream-key", default="events")
    ap.add_argument("--group", default="central", help="consumer group name")
    ap.add_argument("--consumer", default="c1", help="consumer name")
    ap.add_argument("--block-ms", type=int, default=5000)
    ap.add_argument("--count", type=int, default=10)

    ap.add_argument("--out-dir", default="outputs/central_consumer")
    ap.add_argument("--once", action="store_true", help="process once then exit")
    args = ap.parse_args()

    pw = args.redis_password or os.getenv("REDIS_PASSWORD")

    r = redis.Redis(
        host=args.redis_host,
        port=args.redis_port,
        username=args.redis_user,
        password=pw,
        ssl=args.tls,
        decode_responses=False,
        socket_connect_timeout=2.0,
        socket_timeout=5.0,
    )

    stream = args.stream_key
    group = args.group
    consumer = args.consumer

    # ensure group exists
    try:
        r.xgroup_create(stream, group, id="0-0", mkstream=True)
        print(f"[init] created group={group} stream={stream}")
    except redis.exceptions.ResponseError as e:
        if "BUSYGROUP" in str(e):
            pass
        else:
            raise

    out_root = Path(args.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    while True:
        resp = r.xreadgroup(
            groupname=group,
            consumername=consumer,
            streams={stream: ">"},
            count=args.count,
            block=args.block_ms,
        )
        if not resp:
            if args.once:
                print("[done] no messages")
                return
            continue

        # resp: [(stream_name, [(msg_id, {field: value, ...}), ...])]
        for _stream_name, messages in resp:
            for msg_id, fields in messages:
                event_id = _b2s(fields.get(b"event_id"))
                if not event_id:
                    print(f"[WARN] missing event_id in msg {msg_id!r} fields={list(fields.keys())}")
                    r.xack(stream, group, msg_id)
                    continue

                meta = _load_meta(r, event_id)
                thumb_bytes = _load_thumb_bytes(r, event_id)
                thumb = _decode_jpg_bytes(thumb_bytes)

                result = _dummy_ai(meta, thumb)

                # save artifacts
                od = out_root / event_id
                od.mkdir(parents=True, exist_ok=True)
                (od / "meta_from_redis.json").write_text(
                    __import__("json").dumps(meta, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                (od / "thumb.jpg").write_bytes(thumb_bytes)
                (od / "ai_result.json").write_text(
                    __import__("json").dumps(result, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )

                r.xack(stream, group, msg_id)
                print(f"[OK] consumed msg_id={msg_id.decode()} event_id={event_id}")

                if args.once:
                    return


if __name__ == "__main__":
    main()
