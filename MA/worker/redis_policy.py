from worker.redis_client import rd, rd_bin

def save_feature_vector(redis_img_key: str, vector_bytes: bytes, ttl_sec: int):
    """
    feature_vector를 바이너리 hash에 저장하고 TTL을 부여한다.

    - redis_img_key: rd_bin.hgetall() 했던 해시 키(예: eventbin:{event_uid})
    - vector_bytes: ReID 결과 벡터(bytes)
    - ttl_sec: 만료 시간(초)
    """
    if not vector_bytes:
        return
    rd_bin.hset(redis_img_key, "feature_vector", vector_bytes)
    rd.expire(redis_img_key, ttl_sec)
