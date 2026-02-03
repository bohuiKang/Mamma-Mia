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
        _next_id, claimed = rd.xautoclaim(stream, group, consumer, idle_ms, "0-0", count=count)
        return claimed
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

