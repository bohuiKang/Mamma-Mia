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

    # ✅ [CHANGED] 무한 재시도 방지 설정
    max_retry = int(getattr(settings, "MAX_RETRY", 5))
    dlq_stream = getattr(settings, "DLQ_STREAM", "stream:event:dead")

    create_group_if_needed(s_rt, group)
    create_group_if_needed(s_past, group)

    print(f"🚀 AI Worker Started (XREADGROUP) group={group}, consumer={consumer}")
    print(f"   streams: {s_rt} (priority 1), {s_past} (priority 2)")
    print(f"   backend retry via pending: {bool(getattr(settings,'BACKEND_RETRY_VIA_PENDING', True))}")
    print(f"   clip required: {bool(getattr(settings,'CLIP_REQUIRED', False))}")
    print(f"   ✅ [CHANGED] max_retry={max_retry}, dlq_stream={dlq_stream}")

    last_autoclaim_ts = 0.0
    autoclaim_interval_sec = 5.0

    while True:
        try:
            now = time.time()
            if now - last_autoclaim_ts >= autoclaim_interval_sec:
                last_autoclaim_ts = now
                for stream in (s_rt, s_past):
                    claimed = autoclaim_pending(stream, group, consumer, idle_ms=idle_ms, count=claim_count)
                    for mid, mdata in claimed:
                        deliveries = get_delivery_count(stream, group, mid)
                        if _maybe_dlq_and_ack(stream=stream, group=group, msg_id=mid, msg_data=mdata, deliveries=deliveries, reason="autoclaim:exceeded"):
                            continue

                        ok = process_one_event(siglip=siglip, reid=reid, stream_name=stream, msg_id=mid, msg_data=mdata)
                        if ok:
                            rd.xack(stream, group, mid)
                        else:
                            # ✅ [CHANGED] 실패 후에도 deliveries 기준 DLQ 처리
                            deliveries2 = get_delivery_count(stream, group, mid)
                            _maybe_dlq_and_ack(stream=stream, group=group, msg_id=mid, msg_data=mdata, deliveries=deliveries2, reason="autoclaim:failed")

            # 우선순위: realtime 먼저 짧게 block
            resp = readgroup_one(s_rt, group, consumer, block_ms=200, count=1)
            if not resp:
                resp = readgroup_one(s_past, group, consumer, block_ms=1000, count=1)
            if not resp:
                continue

            for stream_name, messages in resp:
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

        except Exception as e:
            print(f"⚠️ Worker loop error: {e}")
            time.sleep(1)
