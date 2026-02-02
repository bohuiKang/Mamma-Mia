# 설정 값 (Redis 주소, 모델 경로, 임계값 등)

# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # Redis 설정
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB = int(os.getenv("REDIS_DB", 0))
    
    # ✅ main.py에서 redis.from_url()로 쓰기 위해 URL도 제공
    REDIS_URL = os.getenv("REDIS_URL") or f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"

    # 모델 설정
    SIGLIP_MODEL_PATH = os.getenv("SIGLIP_PATH", "../../models/siglip2-base")
    REID_WEIGHTS_PATH = os.getenv("REID_PATH", "../../models/osnet_reid")

    # 통신 설정
    BACKEND_URL = os.getenv(
        "BACKEND_URL",
        "http://backend-server:8000/api/v1/search/callback"
    )
    EDGE_PORT = int(os.getenv("EDGE_PORT", 8001)) # 엣지 AI 포트 가정

    # 운영 정책
    # - search:{search_id} 는 1일 보관
    SEARCH_TTL_SEC = int(os.getenv("SEARCH_TTL_SEC", 86400))
    # - 전체 시스템에서 동시에 활성 search 는 1개
    ACTIVE_SEARCH_KEY = os.getenv("ACTIVE_SEARCH_KEY", "active_search")

settings = Settings()