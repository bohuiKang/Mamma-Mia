import redis
from MA.config import settings  # 설정 불러오기

# ✅ 운영용 Redis 클라이언트(전역 싱글톤)
# - rd: Stream/Hash(text) 조회/수정용 (decode_responses=True => str)
# - rd_bin: 바이너리(GET, HSET bytes)용 (decode_responses=False => bytes)
rd = redis.Redis(
    host=getattr(settings, "REDIS_HOST", "localhost"),
    port=int(getattr(settings, "REDIS_PORT", 6379)),
    db=int(getattr(settings, "REDIS_DB", 0)),
    decode_responses=True,
)

rd_bin = redis.Redis(
    host=getattr(settings, "REDIS_HOST", "localhost"),
    port=int(getattr(settings, "REDIS_PORT", 6379)),
    db=int(getattr(settings, "REDIS_DB", 0)),
    decode_responses=False,
)
