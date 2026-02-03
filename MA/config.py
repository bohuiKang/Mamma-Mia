# 설정 값 (Redis 주소, 모델 경로, 임계값 등)
# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # ----------------------------
    # Redis 설정
    # ----------------------------
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB = int(os.getenv("REDIS_DB", 0))
    REDIS_URL = os.getenv("REDIS_URL") or f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"

    # ----------------------------
    # 모델 설정
    # ----------------------------
    SIGLIP_MODEL_PATH = os.getenv("SIGLIP_PATH", "../../models/siglip2-base")
    REID_WEIGHTS_PATH = os.getenv("REID_PATH", "../../models/osnet_reid")  
    SIGLIP_THRESHOLD = float(os.getenv("SIGLIP_THRESHOLD", "0.3")) # SigLIP 임계값(운영 튜닝 값)

    # ----------------------------
    # 통신 설정
    # ----------------------------
    BACKEND_URL = os.getenv(
        "BACKEND_URL",
        "http://backend-server:8000/api/v1/search/callback"
    )
    BACKEND_TIMEOUT_SEC = float(os.getenv("BACKEND_TIMEOUT_SEC", "5"))

    # 백엔드 전송 실패 시 ACK 정책
    # - True: 실패하면 ACK하지 않고 pending으로 남김(Consumer Group 기반 재시도)
    # - False: 실패해도 ACK(유실 허용, 적체 방지)
    BACKEND_RETRY_VIA_PENDING = os.getenv("BACKEND_RETRY_VIA_PENDING", "true").lower() in ("1", "true", "yes")

    # ----------------------------
    # clip 파일 누락/실패 정책
    # ----------------------------
    # - True : clip이 없으면 pending으로 남겨 재시도(clip이 반드시 필요하다는 정책)
    # - False: clip이 없으면 이미지(thumb)만 보내고 ACK(clip은 선택)
    CLIP_REQUIRED = os.getenv("CLIP_REQUIRED", "false").lower() in ("1", "true", "yes")

    EDGE_PORT = int(os.getenv("EDGE_PORT", 8001)) # 엣지 AI 포트 가정

    # ----------------------------
    # 운영 정책 (Redis TTL)
    # ----------------------------
    # - 전체 시스템에서 동시에 활성 search 는 1개
    ACTIVE_SEARCH_KEY = os.getenv("ACTIVE_SEARCH_KEY", "active_search")
    # - search:{search_id} 는 1일 보관
    SEARCH_TTL_SEC = int(os.getenv("SEARCH_TTL_SEC", "86400"))

    # - event:{event_uid}, eventbin:{event_uid}:thumb, eventbin:{event_uid}:clip
    #   유사도 >= threshold => 1일 TTL 연장
    EVENT_MATCH_TTL_SEC = int(os.getenv("EVENT_MATCH_TTL_SEC", "86400"))
    # - 안전장치: TTL이 없는 event 키는 처리중으로 간주하고 짧은 TTL 부여
    EVENT_PROCESSING_TTL_SEC = int(os.getenv("EVENT_PROCESSING_TTL_SEC", "3600"))

    # ----------------------------
    # Stream 키(우선순위 2개 스트림)
    # ----------------------------
    STREAM_REALTIME = os.getenv("STREAM_REALTIME", "stream:event:realtime")
    STREAM_PAST = os.getenv("STREAM_PAST", "stream:event:past")

    # ----------------------------
    # Consumer Group (장애 복구/재시작 안정성)
    # ----------------------------
    STREAM_GROUP = os.getenv("STREAM_GROUP", "ai_workers")
    STREAM_CONSUMER = os.getenv("STREAM_CONSUMER", "worker-1")
    STREAM_AUTOCLAIM_IDLE_MS = int(os.getenv("STREAM_AUTOCLAIM_IDLE_MS", "60000"))
    STREAM_AUTOCLAIM_COUNT = int(os.getenv("STREAM_AUTOCLAIM_COUNT", "10"))

    # ----------------------------
    # DLQ / 최대 재시도 정책 (v2 worker)
    # ----------------------------
    MAX_RETRY = int(os.getenv("MAX_RETRY", "20"))
    DLQ_STREAM = os.getenv("DLQ_STREAM", "stream:event:dead")
    
settings = Settings()