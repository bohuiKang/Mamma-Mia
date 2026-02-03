import base64
from ..config import settings
from .redis_client import rd, rd_bin

def now_ms() -> int:
    import time
    return int(time.time() * 1000)

def ensure_processing_ttl(event_key: str, thumb_key: str, clip_key: str) -> None:
    """✅ 6단계까지 정책 유지: TTL 없는 키(-1)일 때만 처리중 TTL을 부여."""
    try:
        ttl = rd.ttl(event_key)
        if ttl == -1:
            sec = int(getattr(settings, "EVENT_PROCESSING_TTL_SEC", 3600))
            with rd.pipeline() as p:
                p.expire(event_key, sec)
                p.expire(thumb_key, sec)
                p.expire(clip_key, sec)
                p.execute()
    except Exception as e:
        print(f"   ⚠️ [TTL] processing ttl set failed: {e}")

def delete_event_keys(event_key: str, thumb_key: str, clip_key: str) -> None:
    """유사도 미달/데이터 불완전: event + thumb + clip 모두 삭제"""
    with rd.pipeline() as p:
        p.delete(event_key)
        p.delete(thumb_key)
        p.delete(clip_key)
        p.execute()

def extend_match_ttl(event_key: str, thumb_key: str, clip_key: str) -> None:
    """유사도 이상: 1일 TTL로 연장"""
    sec = int(getattr(settings, "EVENT_MATCH_TTL_SEC", 86400))
    with rd.pipeline() as p:
        p.expire(event_key, sec)
        p.expire(thumb_key, sec)
        p.expire(clip_key, sec)
        p.execute()

def record_backend_attempt(event_key: str, ok: bool, err: str | None = None):
    """✅ 4단계: 백엔드 전송 시도/결과를 event hash에 기록
    
    ✅ [CHANGED] backend_attempts 증감 로직 단순화:
    - 실패 시에는 HINCRBY로만 증가(필드 없으면 0에서 시작)
    - 값이 오염되어 HINCRBY가 실패하는 경우에만 'backend_attempts_bad'로 원본값을 남기고 1로 리셋
    """
    try:
        ts = now_ms()
        if ok:
            rd.hset(event_key, mapping={
                "backend_last_ok_ms": str(ts),
                "backend_last_error": "",
            })
            return
        # 실패: attempt 증가
        try:
            rd.hincrby(event_key, "backend_attempts", 1)
        except Exception as inc_e:
            # ✅ [CHANGED] 오염 값 대비: 원본값을 보존하고 1로 재설정
            bad_val = rd.hget(event_key, "backend_attempts")
            rd.hset(event_key, mapping={
                "backend_attempts_bad": str(bad_val)[:200],
                "backend_attempts": "1",
            })
            print(f"   ⚠️ [BACKEND] backend_attempts hincrby failed (reset to 1): {inc_e}")

        rd.hset(event_key, mapping={
            "backend_last_try_ms": str(ts),
            "backend_last_error": (err or "")[:500],
        })
    except Exception as e:
        print(f"   ⚠️ [BACKEND] record attempt failed: {e}")

def record_clip_status(event_key: str, clip_ok: bool, reason: str = ""):
    """✅ 6단계: clip 존재/전송 여부를 event hash에 기록"""
    try:
        rd.hset(event_key, mapping={
            "clip_available": "1" if clip_ok else "0",
            "clip_note": (reason or "")[:200],
        })
    except Exception as e:
        print(f"   ⚠️ [CLIP] record status failed: {e}")

def save_feature_vector(event_key: str, vector_bytes: bytes):
    """ReID feature_vector 저장 (내부용)
    - event:{uid} 해시에 binary field(feature_vector) 저장 + b64 텍스트도 남김(운영 디버그)
    
    ✅ [CHANGED] 키/필드 타입 일관성:
    - Redis key는 str을 그대로 사용(encode 혼용 제거)
    """
    if not vector_bytes:
        return
    try:
        rd_bin.hset(event_key, "feature_vector", vector_bytes)
        rd.hset(event_key, mapping={
            "feature_vector_b64": base64.b64encode(vector_bytes).decode("utf-8"),
        })
    except Exception as e:
        print(f"   ⚠️ [ReID] save feature_vector failed: {e}")
