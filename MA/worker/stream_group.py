from .redis_client import rd

def create_group_if_needed(stream: str, group: str):
    """스트림 컨슈머 그룹을 없으면 생성. (MKSTREAM=True)"""
    try:
        rd.xgroup_create(name=stream, groupname=group, id="$", mkstream=True)
        print(f"✅ Created consumer group: stream={stream}, group={group}")
    except Exception as e:
        if "BUSYGROUP" in str(e):
            return
        raise

def autoclaim_pending(stream: str, group: str, consumer: str, idle_ms: int, count: int):
    """✅ pending 자동 회수(재처리)"""
    try:
        raw_result = rd.xautoclaim(stream, group, consumer, idle_ms, "0-0", count=count)

        if isinstance(raw_result, (list, tuple)) and len(raw_result) >= 2:
            _next_id = raw_result[0]
            claimed = raw_result[1]
            return claimed
        else:
            print(f"   ⚠️ [AUTOCLAIM] Unexpected xautoclaim result format for stream={stream}: {raw_result}")
            return []
    except Exception as e:
        print(f"   ⚠️ [AUTOCLAIM] failed stream={stream}: {e}")
        return []

def readgroup_one(stream: str, group: str, consumer: str, block_ms: int, count: int = 1):
    """XREADGROUP로 신규 메시지(>) 읽기"""
    try:
        return rd.xreadgroup(groupname=group, consumername=consumer, streams={stream: ">"}, count=count, block=block_ms)
    except Exception as e:
        print(f"   ⚠️ [XREADGROUP] failed stream={stream}: {e}")
        return []

def get_delivery_count(stream: str, group: str, msg_id: str) -> int:
    """✅ [CHANGED] Redis delivery count 조회 (XPENDING RANGE)
    - 메시지가 pending에 있을 때: times_delivered 반환
    - 없으면 0 반환
    """
    try:
        rows = rd.xpending_range(stream, group, min=msg_id, max=msg_id, count=1)
        if not rows:
            return 0
        row = rows[0]
        return int(row.get("times_delivered", 0))
    except Exception as e:
        print(f"   ⚠️ [XPENDING] delivery count check failed: {e}")
        return 0

def push_to_dlq(dlq_stream: str, *, source_stream: str, group: str, msg_id: str, msg_data: dict, deliveries: int, reason: str):
    """✅ [CHANGED] DLQ로 메시지 이동"""
    try:
        fields = dict(msg_data)
        fields.update({
            "dlq_source_stream": source_stream,
            "dlq_source_group": group,
            "dlq_source_msg_id": msg_id,
            "dlq_deliveries": str(deliveries),
            "dlq_reason": reason,
        })
        rd.xadd(dlq_stream, fields)
    except Exception as e:
        print(f"   ⚠️ [DLQ] push failed: {e}")
