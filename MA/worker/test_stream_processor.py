import asyncio
import time
import redis.asyncio as redis
import json

from MA.config import settings
from MA.siglip import SigLIPFilter
from MA.reid import ReIDExtractor
from .redis_client import init_redis_clients, close_redis_clients, rd
from .worker_pipeline import process_one_event

# --- Configuration (from runner.py, adapted for xread) ---
# Use unique stream names for testing to avoid conflicts
STREAM_REALTIME = getattr(settings, "STREAM_REALTIME", "stream:event:realtime") + "_test"
STREAM_PAST = getattr(settings, "STREAM_PAST", "stream:event:past") + "_test"



async def process_message(siglip_model, reid_model, stream_name: str, msg_id: str, content: dict):
    """Processes a single message by calling process_one_event."""
    print(f"[{stream_name}] Attempting to process message ID: {msg_id}, Data: {content}")
    try:
        ok = await process_one_event(siglip=siglip_model, reid=reid_model, stream_name=stream_name, msg_id=msg_id, msg_data=content)
        if ok:
            print(f"[{stream_name}] Successfully processed message {msg_id}")
        else:
            print(f"[{stream_name}] Failed to process message {msg_id} (process_one_event returned False)")
    except Exception as e:
        print(f"[{stream_name}] Error processing message {msg_id}: {e}")
        import traceback
        traceback.print_exc()

async def test_stream_processor():
    print("--- Initializing Redis Clients ---")
    await init_redis_clients()

    # 모델 초기화 (프로세스 시작 시 1회)
    siglip = SigLIPFilter(getattr(settings, "SIGLIP_MODEL_PATH"), device_id=0)
    reid = ReIDExtractor(getattr(settings, "REID_WEIGHTS_PATH"))

    stream_high = STREAM_REALTIME
    stream_low = STREAM_PAST

    # Start reading from the latest message ID available when the worker starts.
    # "$" means the latest ID. If you want to read from the beginning, use "0".
    last_id_high = "$"
    last_id_low = "$"
    
    # Ensure streams exist for adding dummy messages if they don't already
    try:
        await rd.xadd(stream_high, {"init": "true"})
        await rd.xdel(stream_high, await rd.xrevrange(stream_high, count=1)) # Remove the init message
        print(f"Ensured stream {stream_high} exists.")
    except Exception:
        pass # Stream likely exists
    try:
        await rd.xadd(stream_low, {"init": "true"})
        await rd.xdel(stream_low, await rd.xrevrange(stream_low, count=1)) # Remove the init message
        print(f"Ensured stream {stream_low} exists.")
    except Exception:
        pass # Stream likely exists

    print("--- Starting Stream Processing Loop (Press Ctrl+C to stop) ---")
    try:
        while True:
            # 1. 우선순위가 높은 스트림 먼저 확인 (Non-blocking)
            # xread returns a list of lists: [[stream_name, [[msg_id, {data}], ...]]]
            high_data = await rd.xread({stream_high: last_id_high}, count=1, block=0)
            
            if high_data and high_data[0][1]: # Check if response is not empty and contains messages
                for stream, messages in high_data: # high_data[0] would be [stream_high, messages_list]
                    for msg_id, content in messages: # messages is a list of [msg_id, {data}]
                        # content is initially a dictionary of byte strings from redis.
                        # Convert byte keys/values to string if necessary.
                        await process_message(siglip, reid, stream, msg_id, content)
                        last_id_high = msg_id # Update last_id_high to the ID of the last processed message
                await asyncio.sleep(0.001) # Small sleep to avoid tight loop after processing
                continue  # 우선순위 데이터를 처리했으면 다시 처음(높은 쪽)으로 돌아감

            # 2. 높은 쪽에 데이터가 없으면 낮은 우선순위 확인 (Non-blocking)
            low_data = await rd.xread({stream_low: last_id_low}, count=1, block=0)
            
            if low_data and low_data[0][1]: # Check if response is not empty and contains messages
                for stream, messages in low_data:
                    for msg_id, content in messages:
                        await process_message(siglip, reid, stream, msg_id, content)
                        last_id_low = msg_id # Update last_id_low to the ID of the last processed message
                await asyncio.sleep(0.001) # Small sleep to avoid tight loop after processing
                continue  # 데이터를 처리했으면 다시 높은 순위부터 확인
            
            # 두 스트림 모두 읽을 내용이 없으면 잠시 대기
            await asyncio.sleep(0.1) 

    except asyncio.CancelledError:
        print("\n--- Stream processing cancelled. ---")
    except Exception as e:
        print(f"--- An error occurred: {e} ---")
        import traceback
        traceback.print_exc() # Print full traceback for debugging
    finally:
        print("--- Closing Redis Clients ---")
        await close_redis_clients()

async def main():
    print("Dummy message generation has been removed.")
    # No dummy messages added. The processor will wait for actual messages.

    await test_stream_processor()

if __name__ == "__main__":
    asyncio.run(main())
