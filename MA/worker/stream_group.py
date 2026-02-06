import redis.exceptions
from . import redis_client # Access redis_client.rd
from MA.config import settings
import json # For push_to_dlq
from datetime import datetime # For push_to_dlq


async def create_group_if_needed(stream: str, group: str):
    try:
        await redis_client.rd.xgroup_create(name=stream, groupname=group, id="0", mkstream=True)
        print(f"✅ Redis Stream group '{group}' created for stream '{stream}'.")
    except redis.exceptions.ResponseError as e:
        if "BUSYGROUP" in str(e):
            print(f"ℹ️ Redis Stream group '{group}' already exists for stream '{stream}'.")
        else:
            print(f"❌ Error creating Redis Stream group: {e}")
            raise

async def autoclaim_pending(stream: str, group: str, consumer: str, idle_ms: int, count: int):
    try:
        claimed_messages = []
        # XAUTOCLAIM start_id should be 0-0 to claim all messages
        # Use 'rd' from redis_client
        # xautoclaim returns tuple: [start_id, [messages], [deleted_ids]]
        response = await redis_client.rd.xautoclaim(
            stream, group, consumer, idle_ms, "0-0", count=count
        )
        if response and response[1]: # messages[1] contains the actual messages
            claimed_messages.extend([(msg_id, dict(msg_data)) for msg_id, msg_data in response[1]])
        return claimed_messages
    except Exception as e:
        print(f"❌ Error during XAUTOCLAIM for stream {stream}: {e}")
        return []

async def readgroup_one(stream: str, group: str, consumer: str, block_ms: int = 1000, count: int = 1):
    try:
        response = await redis_client.rd.xreadgroup(
            group, consumer, {stream: ">"}, count=count, block=block_ms
        )
        return response
    except Exception as e:
        print(f"❌ Error during XREADGROUP for stream {stream}: {e}")
        return []

async def get_delivery_count(stream: str, group: str, msg_id: str) -> int:
    try:
        # XPENDING returns [total_pending_msgs, min_id, max_id, [[consumer_name, num_pending]...]]
        # Change to positional arguments based on redis-py client expectation
        pending_list = await redis_client.rd.xpending_range(stream, group, '-', '+', 100) # Fixed arguments
        for p_msg_id, consumer_name, elapsed_ms, num_deliveries in pending_list:
            if p_msg_id == msg_id: # Removed .decode('utf-8')
                return num_deliveries
        return 0 # Not found in pending, assume 0 deliveries
    except Exception as e:
        print(f"❌ Error getting delivery count for {msg_id}: {e}")
        return 0

async def push_to_dlq(dlq_stream: str, source_stream: str, group: str, msg_id: str, msg_data: dict, deliveries: int, reason: str):
    try:
        dlq_data = {
            "original_stream": source_stream,
            "original_group": group,
            "original_msg_id": msg_id,
            "original_data": json.dumps(msg_data), # Store original message as JSON string
            "deliveries": deliveries,
            "reason": reason,
            "timestamp": datetime.now().isoformat()
        }
        await redis_client.rd.xadd(dlq_stream, dlq_data)
        print(f"🔥 Pushed message {msg_id} to DLQ {dlq_stream} (reason: {reason})")
    except Exception as e:
        print(f"❌ Error pushing to DLQ {dlq_stream}: {e}")