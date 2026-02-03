#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Dict, Any

import redis


# ----------------------------
# Stream constants
# ----------------------------
STREAM_REALTIME_DEFAULT = "stream:event:realtime"
STREAM_PAST_DEFAULT = "stream:event:past"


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
# Helpers
# ----------------------------
def _get_cctv_id(meta: Dict[str, Any]) -> str:
    v = meta.get("cctv_id") or meta.get("camera_id")
    if not v:
        raise KeyError("meta must include cctv_id (or legacy camera_id)")
    return str(v)


def _build_event_uid(cctv_id: str, event_id: str) -> str:
    return f"{cctv_id}_{event_id}"


def _select_stream(
    meta: Dict[str, Any],
    *,
    stream_rt: str,
    stream_past: str,
) -> str:
    p = meta.get("priority", 0)

    # string priority (future-proof)
    if isinstance(p, str):
        s = p.strip().lower()
        if s in ("realtime", "rt", "live"):
            return stream_rt
        if s in ("past", "batch", "history"):
            return stream_past
        try:
            p = int(s)
        except Exception:
            p = 0

    # numeric priority: >= 1 => realtime
    try:
        return stream_rt if int(p) >= 1 else stream_past
    except Exception:
        return stream_past


# ----------------------------
# Meta 변환 (Redis 기준 ref 주입)
# ----------------------------
def prepare_meta_for_redis(meta: Dict[str, Any]) -> Dict[str, str]:
    """
    - image_path / video_path 는 **원본 파일시스템 경로 유지**
    - Redis 저장용 바이너리 key(ref)는 별도 필드로 분리
    - Redis Hash 저장용(str)으로 변환
    """
    event_id = meta["event_id"]
    cctv_id = _get_cctv_id(meta)
    event_uid = _build_event_uid(cctv_id, event_id)

    redis_image_ref = f"eventbin:{event_uid}:thumb"
    redis_video_ref = f"eventbin:{event_uid}:clip"

    meta["event_uid"] = event_uid
    meta["redis_image_ref"] = redis_image_ref
    meta["redis_video_ref"] = redis_video_ref

    # 기존 호환 alias
    meta["image_ref"] = redis_image_ref
    meta["video_ref"] = redis_video_ref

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
    stream_realtime: str = STREAM_REALTIME_DEFAULT,
    stream_past: str = STREAM_PAST_DEFAULT,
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
    cctv_id = _get_cctv_id(meta)
    event_uid = _build_event_uid(cctv_id, event_id)

    thumb_bytes = thumb_path.read_bytes()
    clip_bytes = clip_path.read_bytes()

    k_hash = f"event:{event_uid}".encode()
    k_thumb = f"eventbin:{event_uid}:thumb".encode()
    k_clip = f"eventbin:{event_uid}:clip".encode()

    now_ms = int(time.time() * 1000)

    meta_for_redis = prepare_meta_for_redis(meta)
    meta_for_redis["ingest_ts_ms"] = str(now_ms)
    meta_for_redis["status"] = "ingested"

    stream_key = _select_stream(
        meta,
        stream_rt=stream_realtime,
        stream_past=stream_past,
    )

    with r.pipeline(transaction=True) as pipe:
        pipe.hset(k_hash, mapping=meta_for_redis)
        pipe.set(k_thumb, thumb_bytes)
        pipe.set(k_clip, clip_bytes)

        pipe.xadd(
            stream_key,
            {
                "event_uid": event_uid,
                "ingest_ts_ms": str(now_ms),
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

    ap.add_argument("--stream-realtime", default=STREAM_REALTIME_DEFAULT)
    ap.add_argument("--stream-past", default=STREAM_PAST_DEFAULT)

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
        stream_realtime=args.stream_realtime,
        stream_past=args.stream_past,
    )

    print(f"[OK] ingested event from {args.event_dir}")


if __name__ == "__main__":
    main()
