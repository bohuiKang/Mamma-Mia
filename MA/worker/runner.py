import time
from ..config import settings  # 설정 불러오기

from ..siglip import SigLIPFilter
from ..reid import ReIDExtractor

from .redis_client import rd
from .stream_group import (
    create_group_if_needed,
    autoclaim_pending,
    readgroup_one,
    get_delivery_count,
    push_to_dlq,
)
from .worker_pipeline import process_one_event


def _maybe_dlq_and_ack(*, stream: str, group: str, msg_id: str, msg_data: dict, deliveries: int, reason: str) -> bool:
    """✅ [CHANGED] 최대 재시도 초과 시 DLQ로 보내고 ACK 처리.
    반환 True면 이미 DLQ+ACK 처리 완료.
    """
    max_retry = int(getattr(settings, "MAX_RETRY", 5))
    dlq_stream = getattr(settings, "DLQ_STREAM", "stream:event:dead")

    if max_retry > 0 and deliveries >= max_retry:
        print(f"   🧯 [DLQ] max retry exceeded => deliveries={deliveries}, msg_id={msg_id}, reason={reason}")
        push_to_dlq(
            dlq_stream,
            source_stream=stream,
            group=group,
            msg_id=msg_id,
            msg_data=msg_data,
            deliveries=deliveries,
            reason=reason,
        )
        rd.xack(stream, group, msg_id)
        return True
    return False


def start_worker():
    # 모델 초기화 (프로세스 시작 시 1회)
    siglip = SigLIPFilter(getattr(settings, "SIGLIP_MODEL_PATH"), device_id=0)
    reid = ReIDExtractor(getattr(settings, "REID_WEIGHTS_PATH"))

    group = getattr(settings, "STREAM_GROUP", "ai_workers")
    consumer = getattr(settings, "STREAM_CONSUMER", "worker-1")
    s_rt = getattr(settings, "STREAM_REALTIME", "stream:event:realtime")
    s_past = getattr(settings, "STREAM_PAST", "stream:event:past")

    idle_ms = int(getattr(settings, "STREAM_AUTOCLAIM_IDLE_MS", 60000))
    claim_count = int(getattr(settings, "STREAM_AUTOCLAIM_COUNT", 10))

    max_retry = int(getattr(settings, "MAX_RETRY", 5))
    dlq_stream = getattr(settings, "DLQ_STREAM", "stream:event:dead")

    create_group_if_needed(s_rt, group)
    create_group_if_needed(s_past, group)

    print(f"🚀 AI Worker Started (XREADGROUP) group={group}, consumer={consumer}")
    print(f"   streams: {s_rt} (priority 1), {s_past} (priority 2)")
    print(f"   backend retry via pending: {bool(getattr(settings,'BACKEND_RETRY_VIA_PENDING', True))}")
    print(f"   clip required: {bool(getattr(settings,'CLIP_REQUIRED', False))}")
    print(f"   ✅ max_retry={max_retry}, dlq_stream={dlq_stream}")

    last_autoclaim_ts = 0.0
    autoclaim_interval_sec = 5.0

    def process_messages(stream_name, messages):
        """Helper to process a batch of messages from a stream."""
        for msg_id, msg_data in messages:
            deliveries = get_delivery_count(stream_name, group, msg_id)
            if _maybe_dlq_and_ack(stream=stream_name, group=group, msg_id=msg_id, msg_data=msg_data, deliveries=deliveries, reason="readgroup:exceeded"):
                continue

            ok = process_one_event(siglip=siglip, reid=reid, stream_name=stream_name, msg_id=msg_id, msg_data=msg_data)
            if ok:
                rd.xack(stream_name, group, msg_id)
            else:
                deliveries2 = get_delivery_count(stream_name, group, msg_id)
                _maybe_dlq_and_ack(stream=stream_name, group=group, msg_id=msg_id, msg_data=msg_data, deliveries=deliveries2, reason="readgroup:failed")

    while True:
        try:
            # 1. Autoclaim 처리 (기존 로직 유지)
            now = time.time()
            if now - last_autoclaim_ts >= autoclaim_interval_sec:
                last_autoclaim_ts = now
                for stream in (s_rt, s_past):
                    claimed = autoclaim_pending(stream, group, consumer, idle_ms=idle_ms, count=claim_count)
                    if claimed:
                        process_messages(stream, claimed)

            # 2. 비율 기반 스트림 읽기 (5:1 비율)
            # 2-1. Realtime 스트림에서 최대 5개 메시지 non-blocking으로 읽기
            rt_resp = readgroup_one(s_rt, group, consumer, block_ms=0, count=5)
            if rt_resp:
                for stream_name, messages in rt_resp:
                    process_messages(stream_name, messages)
            
            # 2-2. Past 스트림에서 1개 메시지 blocking으로 읽기
            # (realtime에 메시지가 계속 있어도 past를 처리할 기회를 줌)
            # block_ms를 주어 CPU 사용 방지
            past_resp = readgroup_one(s_past, group, consumer, block_ms=1000, count=1)
            if past_resp:
                for stream_name, messages in past_resp:
                    process_messages(stream_name, messages)

        except Exception as e:
            print(f"⚠️ Worker loop error: {e}")
            time.sleep(1)
