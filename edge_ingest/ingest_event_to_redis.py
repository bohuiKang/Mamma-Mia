#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Dict, Any

import redis


# ----------------------------
# Redis 연결
# ----------------------------
def create_redis_client(
    host: str,
    port: int,
    username: str | None,
    password: str | None,
    use_tls: bool,
    connect_timeout: float,
    socket_timeout: float,
) -> redis.Redis:
    return redis.Redis(
        host=host,
        port=port,
        username=username,
        password=password,
        ssl=use_tls,
        socket_connect_timeout=connect_timeout,
        socket_timeout=socket_timeout,
        decode_responses=False,  # raw bytes 사용
    )


# ----------------------------
# Meta 변환 (Redis 기준 ref 주입)
# ----------------------------
def prepare_meta_for_redis(meta: Dict[str, Any]) -> Dict[str, str]:
    """
    - image_path / video_path 는 **원본 파일시스템 경로 유지**
    - Redis 저장용 바이너리 key(ref)는 별도 필드로 분리
      * redis_image_path / redis_video_path (권장)
      * image_path / video_path (기존 호환 유지용 alias)
    - Redis Hash 저장용(str)으로 변환
    """
    event_id = meta["event_id"]

    redis_image_path = f"eventbin:{event_id}:thumb"
    redis_video_path = f"eventbin:{event_id}:clip"

    # 원본 경로는 유지하고, ref는 별도 필드로 분리
    meta["redis_image_path"] = redis_image_path
    meta["redis_video_path"] = redis_video_path

    # 기존 필드명도 유지(이미 사용하는 소비자가 있을 수 있으니 alias)
    meta["image_path"] = redis_image_path
    meta["video_path"] = redis_video_path

    out: Dict[str, str] = {}
    for k, v in meta.items():
        if v is None:
            continue
        if isinstance(v, bool):
            out[k] = "1" if v else "0"
        else:
            out[k] = str(v)
    return out


# ----------------------------
# Ingest 핵심 로직
# ----------------------------
def ingest_event_dir(
    event_dir: Path,
    r: redis.Redis,
    ttl_sec: int,
    stream_key: str = "events",
) -> None:
    meta_path = event_dir / "meta.json"
    thumb_path = event_dir / "thumb.jpg"
    clip_path = event_dir / "clip.mp4"

    if not meta_path.exists():
        raise FileNotFoundError(meta_path)
    if not thumb_path.exists():
        raise FileNotFoundError(thumb_path)
    if not clip_path.exists():
        raise FileNotFoundError(clip_path)

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    event_id = meta["event_id"]

    # 바이너리 로드
    thumb_bytes = thumb_path.read_bytes()
    clip_bytes = clip_path.read_bytes()

    # Redis key
    k_hash = f"event:{event_id}".encode()
    k_thumb = f"eventbin:{event_id}:thumb".encode()
    k_clip = f"eventbin:{event_id}:clip".encode()

    now_ms = int(time.time() * 1000)

    meta_for_redis = prepare_meta_for_redis(meta)
    meta_for_redis["ingest_ts_ms"] = str(now_ms)
    meta_for_redis["status"] = "ingested"

    # ----------------------------
    # Transaction (MULTI / EXEC)
    # ----------------------------
    with r.pipeline(transaction=True) as pipe:
        pipe.hset(k_hash, mapping=meta_for_redis)
        pipe.set(k_thumb, thumb_bytes)
        pipe.set(k_clip, clip_bytes)

        pipe.xadd(
            stream_key,
            {
                "event_id": event_id,
                "cctv_id": meta.get("cctv_id", ""),
                "priority": meta.get("priority", 0),
                "schema_version": meta.get("schema_version", "v1"),
                "ingest_ts_ms": now_ms,
            },
        )

        if ttl_sec > 0:
            pipe.expire(k_hash, ttl_sec)
            pipe.expire(k_thumb, ttl_sec)
            pipe.expire(k_clip, ttl_sec)

        pipe.execute()


# ----------------------------
# CLI
# ----------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Edge -> Redis direct ingest")
    ap.add_argument("event_dir", help="Directory with meta.json / thumb.jpg / clip.mp4")

    ap.add_argument("--redis-host", required=True)
    ap.add_argument("--redis-port", type=int, default=6379)
    ap.add_argument("--redis-user", default=None)
    ap.add_argument("--redis-password", default=None)
    ap.add_argument("--tls", action="store_true")

    ap.add_argument("--connect-timeout", type=float, default=2.0)
    ap.add_argument("--socket-timeout", type=float, default=5.0)

    ap.add_argument("--ttl-sec", type=int, default=1800)
    ap.add_argument("--stream-key", default="events")

    args = ap.parse_args()

    r = create_redis_client(
        host=args.redis_host,
        port=args.redis_port,
        username=args.redis_user,
        password=args.redis_password,
        use_tls=args.tls,
        connect_timeout=args.connect_timeout,
        socket_timeout=args.socket_timeout,
    )

    ingest_event_dir(
        event_dir=Path(args.event_dir),
        r=r,
        ttl_sec=args.ttl_sec,
        stream_key=args.stream_key,
    )

    print(f"[OK] ingested event from {args.event_dir}")


if __name__ == "__main__":
    main()
