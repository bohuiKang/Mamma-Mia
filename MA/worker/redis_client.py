import redis
from config import settings  # 설정 불러오기

# Redis 연결
# - rd: 스트림/문자열 조회용 (decode_responses=True => msg_data가 str dict)
# - rd_bin: 바이너리(HGETALL) 조회/저장용 (decode_responses=False => bytes dict)
rd = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=True
)
rd_bin = redis.Redis(
    host=settings.REDIS_HOST, port=settings.REDIS_PORT,
    db=settings.REDIS_DB, decode_responses=False
)
