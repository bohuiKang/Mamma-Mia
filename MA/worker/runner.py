import time
import asyncio
from MA.config import settings  # 설정 불러오기

from MA.siglip import SigLIPFilter
from MA.reid import ReIDExtractor

from .redis_client import rd, rd_bin, init_redis_clients, close_redis_clients # Add init/close functions
from . import redis_client # Import the module to access redis_client.rd later
from .stream_group import (
    create_group_if_needed,
    autoclaim_pending,
    readgroup_one,
    get_delivery_count,
    push_to_dlq,
)
from .worker_pipeline import process_one_event


async def _maybe_dlq_and_ack(*, stream: str, group: str, msg_id: str, msg_data: dict, deliveries: int, reason: str) -> bool: # Made async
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
        await redis_client.rd.xack(stream, group, msg_id) # Await xack and access via redis_client.rd
        return True
    return False


async def start_worker():
    await init_redis_clients() # <--- Add this line to initialize async Redis clients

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

    await create_group_if_needed(s_rt, group) # Await call
    await create_group_if_needed(s_past, group) # Await call

    print(f"🚀 AI Worker Started (XREADGROUP) group={group}, consumer={consumer}")
    print(f"   streams: {s_rt} (priority 1), {s_past} (priority 2)")
    print(f"   backend retry via pending: {bool(getattr(settings,'BACKEND_RETRY_VIA_PENDING', True))}")
    print(f"   clip required: {bool(getattr(settings,'CLIP_REQUIRED', False))}")
    print(f"   ✅ max_retry={max_retry}, dlq_stream={dlq_stream}")

    # ✅ [NEW] 비율 기반 스트림 처리를 위한 설정값
    rt_ratio = int(getattr(settings, "REALTIME_STREAM_RATIO", 5))
    past_ratio = int(getattr(settings, "PAST_STREAM_RATIO", 1))
    print(f"   ✅ Stream read ratio: realtime={rt_ratio}, past={past_ratio}")

    last_autoclaim_ts = 0.0
    autoclaim_interval_sec = 5.0


    async def process_messages(stream_name, messages):
        """Helper to process a batch of messages from a stream."""
        print("잘 되고 있니?")
        for msg_id, msg_data in messages:
            deliveries = await get_delivery_count(stream_name, group, msg_id) # Await call
            if await _maybe_dlq_and_ack(stream=stream_name, group=group, msg_id=msg_id, msg_data=msg_data, deliveries=deliveries, reason="readgroup:exceeded"): # Await call
                continue

            ok = await process_one_event(siglip=siglip, reid=reid, stream_name=stream_name, msg_id=msg_id, msg_data=msg_data)
            if ok:
                await redis_client.rd.xack(stream_name, group, msg_id) # Await xack and access via redis_client.rd
            else:
                deliveries2 = await get_delivery_count(stream_name, group, msg_id) # Await call
                await _maybe_dlq_and_ack(stream=stream_name, group=group, msg_id=msg_id, msg_data=msg_data, deliveries=deliveries2, reason="readgroup:failed") # Await call


    while True:
        try:
            # 1. Autoclaim 처리 (기존 로직 유지)
            now = time.time()
            if now - last_autoclaim_ts >= autoclaim_interval_sec:
                last_autoclaim_ts = now
                for stream in (s_rt, s_past):
                    claimed = await autoclaim_pending(stream, group, consumer, idle_ms=idle_ms, count=claim_count) # Await call
                    if claimed:
                        await process_messages(stream, claimed)

            # 2. 비율 기반 스트림 읽기
            # 2-1. Realtime 스트림에서 설정된 비율만큼 non-blocking으로 읽기
            if rt_ratio > 0:
                print(f"[DEBUG Runner] Reading from {s_rt} (non-blocking)...")
                rt_resp = await readgroup_one(s_rt, group, consumer, block_ms=0, count=rt_ratio)
                if rt_resp:
                    print(f"[DEBUG Runner] Found {len(rt_resp[0][1])} messages in {s_rt}.") # Assuming rt_resp[0][1] is messages list
                    for stream_name, messages in rt_resp:
                        await process_messages(stream_name, messages)
                else:
                    print(f"[DEBUG Runner] No new messages in {s_rt}.")


            if past_ratio > 0:
                block_time = 0 if rt_resp else 1000
                print(f"[DEBUG Runner] Reading from {s_past} (block_ms={block_time})...")
                past_resp = await readgroup_one(s_past, group, consumer, block_ms=block_time, count=past_ratio)
                if past_resp:
                    print(f"[DEBUG Runner] Found {len(past_resp[0][1])} messages in {s_past}.") # Assuming past_resp[0][1] is messages list
                    for stream_name, messages in past_resp:
                        await process_messages(stream_name, messages)
                else:
                    print(f"[DEBUG Runner] No new messages in {s_past}.")

            # 두 스트림 모두 읽을 내용이 없으면 잠시 대기
            if not rt_resp and not past_resp:
                 await asyncio.sleep(0.01) # Use asyncio.sleep for async functions

        except Exception as e:
            print(f"⚠️ Worker loop error: {e}")
            await asyncio.sleep(1) # Use asyncio.sleep for async functions