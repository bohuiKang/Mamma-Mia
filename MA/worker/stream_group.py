from .redis_client import rd

def read_one_with_priority(stream_realtime: str, stream_past: str, last_ids: dict):
    """
    ✅ 원본 worker.py의 XREAD 기반 우선순위 소비 구조를 그대로 유지합니다.
    - realtime을 짧게 block 해서 먼저 확인
    - 비어 있으면 past를 더 길게 기다림

    반환:
      - streams: rd.xread 결과 ([(stream_name, [(msg_id, msg_data), ...])])
      - None: 읽은 게 없으면 None
    """
    streams = rd.xread({stream_realtime: last_ids[stream_realtime]}, count=1, block=100)
    if not streams:
        streams = rd.xread({stream_past: last_ids[stream_past]}, count=1, block=1000)
    if not streams:
        return None
    return streams
