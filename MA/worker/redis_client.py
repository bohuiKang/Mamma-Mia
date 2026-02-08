import redis.asyncio as redis
from MA.config import settings  # 설정 불러오기

# Global async Redis clients
rd = None
rd_bin = None

async def init_redis_clients():
    global rd, rd_bin
    if rd is None: # Only initialize if not already
        rd = redis.Redis(
            host=getattr(settings, "REDIS_HOST", "localhost"),
            port=int(getattr(settings, "REDIS_PORT", 6379)),
            db=int(getattr(settings, "REDIS_DB", 0)),
            decode_responses=True,
        )
        # Ensure connection is established
        await rd.ping()
        print("✅ [Redis] Async text client connected.")

    if rd_bin is None: # Only initialize if not already
        rd_bin = redis.Redis(
            host=getattr(settings, "REDIS_HOST", "localhost"),
            port=int(getattr(settings, "REDIS_PORT", 6379)),
            db=int(getattr(settings, "REDIS_DB", 0)),
            decode_responses=False,
        )
        # Ensure connection is established
        await rd_bin.ping()
        print("✅ [Redis] Async binary client connected.")

async def close_redis_clients():
    global rd, rd_bin
    if rd:
        await rd.close()
        rd = None
    if rd_bin:
        await rd_bin.close()
        rd_bin = None