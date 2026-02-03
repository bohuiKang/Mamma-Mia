from config import settings

from .redis_client import rd, rd_bin
from .image_utils import crop_image_from_bytes
from .redis_policy import (
    ensure_processing_ttl,
    delete_event_keys,
    extend_match_ttl,
    record_clip_status,
    save_feature_vector,
)
from .backend_sender import send_to_backend


def process_one_event(*, siglip, reid, stream_name: str, msg_id: str, msg_data: dict) -> bool:
    """ 운영용 1건 처리
    반환:
      - True  : ACK 해도 됨
      - False : ACK 금지(pending 유지)
    """
    try:
        s_rt = getattr(settings, "STREAM_REALTIME", "stream:event:realtime")
        priority_code = 1 if stream_name == s_rt else 2

        event_uid = msg_data.get("event_uid")
        if not event_uid:
            print("   ⚠️ missing event_uid in stream msg")
            return True
        
        ingest_ts_ms = msg_data.get("ingest_ts_ms")
        if ingest_ts_ms is not None:
            try:
                ingest_ts_ms = int(ingest_ts_ms)
            except Exception:
                ingest_ts_ms = None

        event_key = f"event:{event_uid}"
        thumb_key = f"eventbin:{event_uid}:thumb"
        clip_key = f"eventbin:{event_uid}:clip"

        print(f"\n✅ Task: {event_uid} (stream={stream_name}, msg_id={msg_id})")

        # ✅ 6단계: 처리중 TTL 안전장치
        ensure_processing_ttl(event_key, thumb_key, clip_key)

        meta = rd.hgetall(event_key)
        if not meta:
            print(f"   ⚠️ meta missing => delete all keys: {event_key}")
            delete_event_keys(event_key, thumb_key, clip_key)
            return True

        # ✅ 5단계: thumb 먼저 GET (clip은 통과 후에 GET)
        img_binary = rd_bin.get(thumb_key)  # ✅ [CHANGED] encode() 제거
        if not img_binary:
            print(f"   ⚠️ thumb missing => delete all keys: {thumb_key}")
            delete_event_keys(event_key, thumb_key, clip_key)
            return True
        
        # bbox는 meta에 저장된 x1,y1,x2,y2 사용
        try:
            bbox = [
                float(meta.get("x1", "0")),
                float(meta.get("y1", "0")),
                float(meta.get("x2", "0")),
                float(meta.get("y2", "0")),
            ]
        except Exception:
            bbox = [0, 0, 0, 0]

        search_id = meta.get("search_id", "") or meta.get("searchId", "")
        if not search_id:
            print("   ⚠️ search_id missing (keep pending)")
            return False  # 검색 유지/재처리

        english_query = rd.hget(f"search:{search_id}", "english_query")
        if not english_query:
            print(f"   ⚠️ Query missing for search_id={search_id} (keep pending)")
            return False

        cropped = crop_image_from_bytes(img_binary, bbox)
        if cropped is None:
            delete_event_keys(event_key, thumb_key, clip_key)
            return True
        
        siglip_score = float(siglip.get_score(cropped, english_query))
        print(f"   🔎 SigLIP siglip_score={siglip_score:.4f} (th={getattr(settings,'SIGLIP_THRESHOLD',0.3)})")

        rd.hset(event_key, mapping={
            "siglip_score": str(siglip_score),
            "siglip_query": str(english_query),
        })

        if siglip_score < float(getattr(settings, "SIGLIP_THRESHOLD", 0.3)):
            print("   ❌ below threshold => delete event/meta/bin")
            delete_event_keys(event_key, thumb_key, clip_key)
            return True

        # ReID feature vector 저장(내부용)
        vector = reid.extract(cropped)
        vector_bytes = reid.to_bytes(vector) if vector is not None else None
        if vector_bytes:
            save_feature_vector(event_key, vector_bytes)

        # ✅ 매칭이면 1일 TTL 연장
        extend_match_ttl(event_key, thumb_key, clip_key)

        metadata = {
            "cctv_id": meta.get("cctv_id", meta.get("camera_id", "")),
            "search_id": search_id,
            "clip_start_time": meta.get("clip_start_time", ""),
            "clip_end_time": meta.get("clip_end_time", ""),
            "duration_sec": meta.get("duration_sec", ""),
            "priority": priority_code,
        }

        # ✅ 6단계: clip 누락 정책 분기
        clip_binary = rd_bin.get(clip_key)  # ✅ [CHANGED] encode() 제거
        if not clip_binary:
            record_clip_status(event_key, clip_ok=False, reason="clip missing in redis")
            if bool(getattr(settings, "CLIP_REQUIRED", False)):
                print("   ⚠️ clip missing & CLIP_REQUIRED=true => keep pending for retry")
                return False  # ACK 금지
            print("   ⚠️ clip missing => send image only (CLIP_REQUIRED=false)")
        else:
            record_clip_status(event_key, clip_ok=True, reason="clip loaded")

        # ✅ 4단계: 백엔드 전송 성공 여부에 따라 ACK 결정
        return send_to_backend(
            metadata=metadata,
            event_uid=event_uid,
            siglip_score=siglip_score,
            img_binary=img_binary,
            clip_binary=clip_binary,
            ingest_ts_ms=ingest_ts_ms,
        )

    except Exception as e:
        print(f"   ⚠️ process error: {e}")
        return False