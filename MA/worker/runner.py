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
        print("[RUNNER_DEBUG] process_messages: Starting...")
        for msg_id, msg_data in messages:
            print(f"[RUNNER_DEBUG] process_messages: Loop for msg_id={msg_id}")
            
            print(f"[RUNNER_DEBUG] process_messages: BEFORE await get_delivery_count (1)")
            deliveries = await get_delivery_count(stream_name, group, msg_id)
            print(f"[RUNNER_DEBUG] process_messages: AFTER await get_delivery_count (1), deliveries={deliveries}")

            print(f"[RUNNER_DEBUG] process_messages: BEFORE await _maybe_dlq_and_ack (1)")
            if await _maybe_dlq_and_ack(stream=stream_name, group=group, msg_id=msg_id, msg_data=msg_data, deliveries=deliveries, reason="readgroup:exceeded"):
                print(f"[RUNNER_DEBUG] process_messages: AFTER await _maybe_dlq_and_ack (1) - SKIPPED")
                continue
            print(f"[RUNNER_DEBUG] process_messages: AFTER await _maybe_dlq_and_ack (1) - CONTINUING")

            ok = False
            try:
                print(f"[RUNNER_DEBUG] process_messages: BEFORE await asyncio.wait_for(process_one_event)")
                ok = await asyncio.wait_for(
                    process_one_event(siglip=siglip, reid=reid, stream_name=stream_name, msg_id=msg_id, msg_data=msg_data),
                    timeout=float(getattr(settings, "WORKER_TASK_TIMEOUT_SEC", 60))
                )
                print(f"[RUNNER_DEBUG] process_messages: AFTER await asyncio.wait_for(process_one_event), ok={ok}")
            except asyncio.TimeoutError:
                print(f"❌ [Task:{msg_id}] Processing timed out after {getattr(settings, 'WORKER_TASK_TIMEOUT_SEC', 60)} seconds.")
                ok = False
            except Exception as e: # Catch other exceptions during processing
                print(f"⚠️ [Task:{msg_id}] Error during process_one_event: {e}")
                ok = False
            
            if ok:
                print(f"[RUNNER_DEBUG] process_messages: BEFORE await redis_client.rd.xack")
                await redis_client.rd.xack(stream_name, group, msg_id)
                print(f"[RUNNER_DEBUG] process_messages: AFTER await redis_client.rd.xack")
            else:
                print(f"[RUNNER_DEBUG] process_messages: BEFORE await get_delivery_count (2)")
                deliveries2 = await get_delivery_count(stream_name, group, msg_id)
                print(f"[RUNNER_DEBUG] process_messages: AFTER await get_delivery_count (2), deliveries={deliveries2}")

                print(f"[RUNNER_DEBUG] process_messages: BEFORE await _maybe_dlq_and_ack (2)")
                await _maybe_dlq_and_ack(stream=stream_name, group=group, msg_id=msg_id, msg_data=msg_data, deliveries=deliveries2, reason="readgroup:failed_or_timeout")
                print(f"[RUNNER_DEBUG] process_messages: AFTER await _maybe_dlq_and_ack (2)")
        print("[RUNNER_DEBUG] process_messages: Finished.")


    while True:
        try:
            # 1. Autoclaim 처리 (기존 로직 유지)
            now = time.time()
            if now - last_autoclaim_ts >= autoclaim_interval_sec:
                print("[RUNNER_DEBUG] MainLoop: Checking for autoclaim...")
                last_autoclaim_ts = now
                for stream in (s_rt, s_past):
                    print(f"[RUNNER_DEBUG] MainLoop: BEFORE await autoclaim_pending for {stream}")
                    claimed = await autoclaim_pending(stream, group, consumer, idle_ms=idle_ms, count=claim_count)
                    print(f"[RUNNER_DEBUG] MainLoop: AFTER await autoclaim_pending for {stream}, found {len(claimed)} claimed messages.")
                    if claimed:
                        print(f"[RUNNER_DEBUG] MainLoop: BEFORE await process_messages for claimed")
                        await process_messages(stream, claimed)
                        print(f"[RUNNER_DEBUG] MainLoop: AFTER await process_messages for claimed")

            # 2. 비율 기반 스트림 읽기
            rt_resp = None # Ensure rt_resp is defined
            # 2-1. Realtime 스트림에서 설정된 비율만큼 non-blocking으로 읽기
            if rt_ratio > 0:
                print(f"[RUNNER_DEBUG] MainLoop: BEFORE await readgroup_one for {s_rt}")
                try:
                    rt_resp = await asyncio.wait_for(
                        readgroup_one(s_rt, group, consumer, block_ms=0, count=rt_ratio),
                        timeout=5.0
                    )
                except asyncio.TimeoutError:
                    print(f"❌ [RUNNER_DEBUG] MainLoop: TIMEOUT while reading from {s_rt}!")
                    rt_resp = None
                print(f"[RUNNER_DEBUG] MainLoop: AFTER await readgroup_one for {s_rt}, response: {'Yes' if rt_resp else 'No'}")
                if rt_resp:
                    for stream_name, messages in rt_resp:
                        print(f"[RUNNER_DEBUG] MainLoop: BEFORE await process_messages for {stream_name}")
                        await process_messages(stream_name, messages)
                        print(f"[RUNNER_DEBUG] MainLoop: AFTER await process_messages for {stream_name}")

            past_resp = None # Ensure past_resp is defined
            if past_ratio > 0:
                block_time = 0 if rt_resp else 1000
                print(f"[RUNNER_DEBUG] MainLoop: BEFORE await readgroup_one for {s_past} (block_ms={block_time})")
                try:
                    past_resp = await asyncio.wait_for(
                        readgroup_one(s_past, group, consumer, block_ms=block_time, count=past_ratio),
                        timeout=5.0
                    )
                except asyncio.TimeoutError:
                    print(f"❌ [RUNNER_DEBUG] MainLoop: TIMEOUT while reading from {s_past}!")
                    past_resp = None

                print(f"[RUNNER_DEBUG] MainLoop: AFTER await readgroup_one for {s_past}, response: {'Yes' if past_resp else 'No'}")
                if past_resp:
                    for stream_name, messages in past_resp:
                        print(f"[RUNNER_DEBUG] MainLoop: BEFORE await process_messages for {stream_name}")
                        await process_messages(stream_name, messages)
                        print(f"[RUNNER_DEBUG] MainLoop: AFTER await process_messages for {stream_name}")

            # 두 스트림 모두 읽을 내용이 없으면 잠시 대기
            if not rt_resp and not past_resp:
                print(f"[RUNNER_DEBUG] MainLoop: No messages found in any stream. Sleeping.")
                print(f"[RUNNER_DEBUG] MainLoop: BEFORE await asyncio.sleep(0.01)")
                await asyncio.sleep(0.01)
                print(f"[RUNNER_DEBUG] MainLoop: AFTER await asyncio.sleep(0.01)")

        except Exception as e:
            print(f"⚠️ Worker loop error: {e}")
            await asyncio.sleep(1) # Use asyncio.sleep for async functions