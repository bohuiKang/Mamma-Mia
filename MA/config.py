# 설정 값 (Redis 주소, 모델 경로, 임계값 등)
# config.py
import os
from dotenv import load_dotenv
from pathlib import Path # Path 모듈 임포트 추가

load_dotenv()

# PROJECT_ROOT를 현재 config.py 파일 기준으로 정의
# config.py가 MA 폴더 안에 있다고 가정하고, MA/config.py -> MA -> 프로젝트 루트
PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings:
    # ----------------------------
    # Redis 설정
    # ----------------------------
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB = int(os.getenv("REDIS_DB", 0))
    REDIS_URL = os.getenv("REDIS_URL") or f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"

    # ----------------------------
    # AI 모델 경로 설정
    # ----------------------------
    # models 폴더는 PROJECT_ROOT 아래에 있다고 가정
    SIGLIP_MODEL_PATH = os.getenv("SIGLIP_PATH", str(PROJECT_ROOT / "models" / "siglip2-base"))
    REID_WEIGHTS_PATH = str(PROJECT_ROOT / "models" / "osnet_reid" / "pytorch_model.bin")  
    SIGLIP_THRESHOLD = float(os.getenv("SIGLIP_THRESHOLD", "0.3")) # SigLIP 임계값(운영 튜닝 값)

    # ----------------------------
    # 스토리지 경로 설정 (새로 추가)
    # ----------------------------
    MAMIA_STORAGE_PATH = os.getenv("MAMIA_STORAGE_PATH", str(PROJECT_ROOT / "./storage"))

    # ----------------------------
    # 백엔드 통신 설정
    # ----------------------------
    # 백엔드 기본 URL (엔드포인트 경로는 별도 설정 변수 사용)
    BACKEND_URL = os.getenv(
        "BACKEND_URL",
        "http://3.36.97.125:8000" # 변경: 엔드포인트 경로 제거하고 기본 URL만 남김
    )
    # AI 워커가 최종 분석 결과를 전송할 콜백 엔드포인트 경로 (새로 추가)
    BACKEND_CALLBACK_ENDPOINT = os.getenv("BACKEND_CALLBACK_ENDPOINT", "/api/v1/search/callback")
    # ingest_api가 완료 신호를 전송할 엔드포인트 경로 (새로 추가)
    BACKEND_COMPLETE_ENDPOINT = os.getenv("BACKEND_COMPLETE_ENDPOINT", "/api/v1/search/callback/complete")


    BACKEND_TIMEOUT_SEC = float(os.getenv("BACKEND_TIMEOUT_SEC", "10")) # Default를 10초로 변경 (backend_sender와 일관성 유지)
    
    # 백엔드 전송 실패 시 ACK 정책
    BACKEND_RETRY_VIA_PENDING = os.getenv("BACKEND_RETRY_VIA_PENDING", "true").lower() in ("1", "true", "yes")

    # ----------------------------
    # clip 파일 누락/실패 정책
    # ----------------------------
    CLIP_REQUIRED = os.getenv("CLIP_REQUIRED", "false").lower() in ("1", "true", "yes")

    EDGE_PORT = int(os.getenv("EDGE_PORT", 8001)) # 엣지 AI 포트 가정

    # ----------------------------
    # 운영 정책 (Redis TTL 및 Search 관리)
    # ----------------------------
    ACTIVE_SEARCH_KEY = os.getenv("ACTIVE_SEARCH_KEY", "active_search")
    SEARCH_TTL_SEC = int(os.getenv("SEARCH_TTL_SEC", "86400")) # search:{search_id} 는 1일 보관
    EVENT_MATCH_TTL_SEC = int(os.getenv("EVENT_MATCH_TTL_SEC", "86400")) # 유사도 >= threshold => 1일 TTL 연장
    EVENT_PROCESSING_TTL_SEC = int(os.getenv("EVENT_PROCESSING_TTL_SEC", "3600")) # 안전장치: TTL이 없는 event 키는 처리중으로 간주하고 짧은 TTL 부여

    # ----------------------------
    # Stream 키 (우선순위 2개 스트림)
    # ----------------------------
    STREAM_REALTIME = os.getenv("STREAM_REALTIME", "stream:event:realtime")
    STREAM_PAST = os.getenv("STREAM_PAST", "stream:event:past")

    # ----------------------------
    # Consumer Group (장애 복구/재시작 안정성)
    # ----------------------------
    STREAM_GROUP = os.getenv("STREAM_GROUP", "ai_workers")
    STREAM_CONSUMER = os.getenv("STREAM_CONSUMER", "worker-1")
    STREAM_AUTOCLAIM_IDLE_MS = int(os.getenv("STREAM_AUTOCLAIM_IDLE_MS", "10000"))
    STREAM_AUTOCLAIM_COUNT = int(os.getenv("STREAM_AUTOCLAIM_COUNT", "10"))

    # ----------------------------
    # DLQ / 최대 재시도 정책 (v2 worker)
    # ----------------------------
    MAX_RETRY = int(os.getenv("MAX_RETRY", "20"))
    DLQ_STREAM = os.getenv("DLQ_STREAM", "stream:event:dead")

    # ----------------------------
    # 스케줄링 비율 (runner.py) (새로 추가)
    # ----------------------------
    REALTIME_STREAM_RATIO = int(os.getenv("REALTIME_STREAM_RATIO", 3)) # realtime 스트림에서 한 번에 읽을 메시지 수
    PAST_STREAM_RATIO = int(os.getenv("PAST_STREAM_RATIO", 1)) # past 스트림에서 한 번에 읽을 메시지 수
    
    # ----------------------------
    # Worker Settings (새로 추가)
    # ----------------------------
    WORKER_TASK_TIMEOUT_SEC = int(os.getenv("WORKER_TASK_TIMEOUT_SEC", 5)) # 단일 워커 태스크 최대 허용 시간

settings = Settings()