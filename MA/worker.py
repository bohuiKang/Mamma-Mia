import redis
import json
import time
import requests
import numpy as np
import cv2  # 이미지 처리를 위해 추가

from siglip import SigLIPFilter
from reid import ReIDExtractor
from config import settings # 설정 불러오기

# Redis 연결
# - rd: 스트림/문자열 조회용 (decode_responses=True => msg_data가 str dict)
# - rd_bin: 바이너리(GET/SET/HSET bytes) 조회/저장용 (decode_responses=False => bytes)
rd = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=True
)
rd_bin = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=False
)

def crop_image_from_bytes(image_bytes: bytes, bbox_list: list[float | int]):
    """
    - image_bytes: JPEG bytes
    - bbox_list: [x1, y1, x2, y2] (pixel 좌표)
    반환: cropped image (np.ndarray, BGR) 또는 None
    """
    try:
        # 1) 이미지 디코딩 (JPEG bytes -> BGR ndarray)
        nparr = np.frombuffer(image_bytes, np.uint8)
        full_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if full_image is None:
            print("   ❌ [Crop] image decode failed")
            return None
        
        if not isinstance(bbox_list, list) or len(bbox_list) != 4:
            print(f"   ❌ [Crop] invalid bbox format: {bbox_list!r}")
            return None

        # 2) bbox 파싱: b"[x1,y1,x2,y2]" -> list[int]
        x1, y1, x2, y2 = bbox_list
        #    안전하게 int 변환
        x1, y1, x2, y2 = int(float(x1)), int(float(y1)), int(float(x2)), int(float(y2))

        # 3) 좌표 유효성 검사 & 클리핑
        h, w = full_image.shape[:2]
        x1 = max(0, min(w, x1))
        x2 = max(0, min(w, x2))
        y1 = max(0, min(h, y1))
        y2 = max(0, min(h, y2))

        if x1 >= x2 or y1 >= y2:
            print(f"   ❌ [Crop] invalid clipped bbox: {(x1,y1,x2,y2)}")
            return None
        
        # 4) Crop
        cropped_img = full_image[y1:y2, x1:x2]
        if cropped_img.size == 0:
            print("   ❌ [Crop] empty crop")
            return None

        return cropped_img

    except Exception as e:
        print(f"   ❌ [Crop Error] {e}")
        return None

def _ensure_processing_ttl(event_key: str, thumb_key: str, clip_key: str) -> None:
    """안전장치: TTL이 없는 키(-1)에만 처리중 TTL을 부여."""
    try:
        ttl = rd.ttl(event_key)
        # -2: key 없음, -1: expire 없음, >=0: 남은 TTL(sec)
        if ttl == -1:
            sec = int(settings.EVENT_PROCESSING_TTL_SEC)
            with rd.pipeline() as p:
                p.expire(event_key, sec)
                p.expire(thumb_key, sec)
                p.expire(clip_key, sec)
                p.execute()
    except Exception as e:
        print(f"   ⚠️ [TTL] processing ttl set failed: {e}")


def _delete_event_keys(event_key: str, thumb_key: str, clip_key: str) -> None:
    """유사도 미달: event + thumb + clip 모두 삭제"""
    with rd.pipeline() as p:
        p.delete(event_key)
        p.delete(thumb_key)
        p.delete(clip_key)
        p.execute()


def _extend_match_ttl(event_key: str, thumb_key: str, clip_key: str) -> None:
    """유사도 이상: 1일 TTL로 연장"""
    sec = int(settings.EVENT_MATCH_TTL_SEC)
    with rd.pipeline() as p:
        p.expire(event_key, sec)
        p.expire(thumb_key, sec)
        p.expire(clip_key, sec)
        p.execute()


def send_to_backend(metadata, event_uid, siglip_score, img_binary, clip_binary=None, ingest_ts_ms=None):
    """
    ✅ 요구사항: 백엔드 전송은 원본 full image(img_binary)를 보냄
    """
    # 메타데이터 구성
    payload = {
        "event_uid": event_uid,
        "cctv_id": metadata.get("cctv_id"),
        "search_id": metadata.get("search_id"),
        "clip_start_time": metadata.get("clip_start_time"),
        "clip_end_time": metadata.get("clip_end_time"),
        "duration_sec": metadata.get("duration_sec"),
        "priority": metadata.get("priority"),
        "siglip_score": siglip_score,
    }
    if ingest_ts_ms is not None:
        payload["ingest_ts_ms"] = ingest_ts_ms

    # 파일 전송
    files = {
        "web_image_path": (f"image.jpg", img_binary, "image/jpeg")
    }
    if clip_binary:
        files["web_clip_path"] = (f"clip.mp4", clip_binary, "video/mp4")

    try:
        resp = requests.post(
            settings.BACKEND_URL,
            data={"payload": json.dumps(payload)},
            files=files, 
            timeout=5
            )
        print(f"   ✅ Backend response: {resp.status_code}")
        
    except Exception as e:
        print(f"   ⚠️ Backend send failed: {e}")

def start_worker():
    # 1) 모델 초기화 (프로세스 시작 시 1회)
    siglip = SigLIPFilter(settings.SIGLIP_MODEL_PATH, device_id=0)
    reid = ReIDExtractor(settings.REID_WEIGHTS_PATH)
    
    STREAM_REALTIME = settings.STREAM_REALTIME
    STREAM_PAST = settings.STREAM_PAST

    # Stream ID 초기화: "$"는 "지금부터 들어오는 신규 메시지만"
    last_ids = {STREAM_REALTIME: "$", STREAM_PAST: "$"}

    print("🚀 AI Worker Started (event_uid -> event hash + eventbin thumb/clip)...")

    while True:
        try:
            # 1) Redis Stream 읽기 (우선순위: realtime -> past)
            # - realtime은 짧게 block해서 빠르게 반응
            # - realtime이 비어있으면 past를 더 길게 기다림
            streams = rd.xread({STREAM_REALTIME: last_ids[STREAM_REALTIME]}, count=1, block=100)

            if not streams:
                streams = rd.xread({STREAM_PAST: last_ids[STREAM_PAST]}, count=1, block=1000)

            if not streams:
                continue

            for stream_name, messages in streams:
                # 이번에 읽은 마지막 메시지 id로 갱신
                last_ids[stream_name] = messages[-1][0]

                for msg_id, msg_data in messages:
                    # - realtime stream이면 1 / past stream이면 2       
                    priority_code = 1 if stream_name == STREAM_REALTIME else 2
                    # ✅ stream에는 event_uid만 존재
                    event_uid = msg_data.get("event_uid")
                    ingest_ts_ms = msg_data.get("ingest_ts_ms")
                    if ingest_ts_ms is not None:
                        try:
                            ingest_ts_ms = int(ingest_ts_ms)
                        except Exception:
                            ingest_ts_ms = None

                    if not event_uid:
                        print("   ⚠️ missing event_uid in stream msg")
                        continue

                    event_key = f"event:{event_uid}"
                    thumb_key = f"eventbin:{event_uid}:thumb"
                    clip_key = f"eventbin:{event_uid}:clip"

                    print(f"\n✅ Task Received: {event_uid} (stream={stream_name})")

                    # 2) 안전장치 TTL: TTL이 없다면 처리중 TTL을 부여(워커 다운 시 무한 적재 방지)
                    _ensure_processing_ttl(event_key, thumb_key, clip_key)

                    # 3) event meta 조회 (문자열 hash)
                    meta = rd.hgetall(event_key)
                    if not meta:
                        print(f"   ⚠️ meta missing: {event_key}")
                        # meta가 없는데 바이너리만 남아 있을 수 있으니 짧은 TTL로 유지하거나 삭제 판단은 운영정책에 따름.
                        # 여기서는 안전하게 바이너리도 같이 삭제(유실/불일치 방지)
                        _delete_event_keys(event_key, thumb_key, clip_key)
                        continue
                    
                    # 4) thumb/clip 바이너리 조회 (GET)
                    img_binary = rd_bin.get(thumb_key.encode())
                    clip_binary = rd_bin.get(clip_key.encode()) # encode()는 redis-py에서 bytes 키를 쓰기 위해 key 문자열을 bytes로 변환하는 것.

                    if not img_binary:
                        print(f"   ⚠️ thumb missing: {thumb_key}")
                        _delete_event_keys(event_key, thumb_key, clip_key)
                        continue

                    # 5) bbox 구성 (meta에 x1,y1,x2,y2가 문자열로 저장된다는 전제)
                    try:
                        bbox = [
                            float(meta.get("x1", "0")),
                            float(meta.get("y1", "0")),
                            float(meta.get("x2", "0")),
                            float(meta.get("y2", "0")),
                        ]
                    except Exception:
                        bbox = [0, 0, 0, 0]

                    # 6) search_id -> english_query 조회
                    search_id = meta.get("search_id", "") or meta.get("searchId", "")
                    if not search_id:
                        print("   ⚠️ search_id missing in meta (skip)")
                        # search_id 없으면 비교 불가. 무한 적재 방지 위해 처리중 TTL 유지하고 패스
                        continue

                    english_query = rd.hget(f"search:{search_id}", "english_query")
                    if not english_query:
                        print(f"   ⚠️ Query not found for search_id: {search_id}")
                        continue

                    # 7) Crop (SigLIP은 bbox 영역 기반), Backend는 full image 전송 유지
                    cropped = crop_image_from_bytes(img_binary, bbox)
                    if cropped is None:
                        print("   ⚠️ crop failed")
                        _delete_event_keys(event_key, thumb_key, clip_key)
                        continue

                    # 8) SigLIP score
                    siglip_score = siglip.get_score(cropped, english_query)
                    print(f"   🔎 SigLIP siglip_score={siglip_score:.4f} (th={settings.SIGLIP_THRESHOLD})")

                    # meta에 스코어 기록(문자열)
                    rd.hset(event_key, mapping={
                        "siglip_score": str(siglip_score),
                        "siglip_query": str(english_query),
                    })

                    # 9) threshold 판정
                    if siglip_score < settings.SIGLIP_THRESHOLD:
                        print("   ❌ below threshold => delete event/meta/bin")
                        _delete_event_keys(event_key, thumb_key, clip_key)
                        continue

                    # 10) ReID feature vector 추출 및 event hash에 저장
                    vector = reid.extract(cropped)
                    vector_bytes = reid.to_bytes(vector) if vector is not None else None

                    if vector_bytes:
                        # feature_vector는 event hash 안에 포함 (bytes 저장)
                        # + 백엔드/다른 소비자가 필요하면 base64 string도 함께 저장
                        rd_bin.hset(event_key.encode(), b"feature_vector", vector_bytes)
                        rd.hset(event_key, mapping={
                            "feature_vector_b64": base64.b64encode(vector_bytes).decode("utf-8"),
                        })

                    # 11) 유사도 이상 => 1일 TTL 연장 (event + thumb + clip)
                    _extend_match_ttl(event_key, thumb_key, clip_key)

                    # 12) 백엔드 전송
                    metadata = {
                        "cctv_id": meta.get("cctv_id", meta.get("camera_id", "")),
                        "search_id": search_id,
                        "clip_start_time": meta.get("clip_start_time", ""),
                        "clip_end_time": meta.get("clip_end_time", ""),
                        "duration_sec": meta.get("duration_sec", ""),
                        "priority": priority_code,
                    }
                    send_to_backend(metadata, event_uid, siglip_score, img_binary, clip_binary, ingest_ts_ms)

        except Exception as e:
            print(f"⚠️ Worker Error: {e}")
            time.sleep(1)

if __name__ == "__main__":
    start_worker()