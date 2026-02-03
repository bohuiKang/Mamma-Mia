import time
from config import settings  # 설정 불러오기

from siglip import SigLIPFilter
from reid import ReIDExtractor

from .redis_client import rd
from .stream_group import (
    create_group_if_needed,
    autoclaim_pending,
    readgroup_one,
)
from .worker_pipeline import process_one_event

def start_worker():
    # 1) 모델 초기화 (프로세스 시작 시 1회)
    siglip = SigLIPFilter(getattr(settings, "SIGLIP_MODEL_PATH"), device_id=0)
    reid = ReIDExtractor(getattr(settings, "REID_WEIGHTS_PATH"))

    group = getattr(settings, "STREAM_GROUP", "ai_workers")
    consumer = getattr(settings, "STREAM_CONSUMER", "worker-1")
    s_rt = getattr(settings, "STREAM_REALTIME", "stream:event:realtime")
    s_past = getattr(settings, "STREAM_PAST", "stream:event:past")

    idle_ms = int(getattr(settings, "STREAM_AUTOCLAIM_IDLE_MS", 60000))
    claim_count = int(getattr(settings, "STREAM_AUTOCLAIM_COUNT", 10))

    create_group_if_needed(s_rt, group)
    create_group_if_needed(s_past, group)

    print(f"🚀 AI Worker Started (XREADGROUP) group={group}, consumer={consumer}")
    print(f"   streams: {s_rt} (priority 1), {s_past} (priority 2)")
    print(f"   backend retry via pending: {bool(getattr(settings,'BACKEND_RETRY_VIA_PENDING', True))}")
    print(f"   clip required: {bool(getattr(settings,'CLIP_REQUIRED', False))}")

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
                        ok = process_one_event(siglip=siglip, reid=reid, stream_name=stream, msg_id=mid, msg_data=mdata)
                        if ok:
                            rd.xack(stream, group, mid)

            # 우선순위: realtime 먼저 짧게 block
            resp = readgroup_one(s_rt, group, consumer, block_ms=200, count=1)
            if not resp:
                resp = readgroup_one(s_past, group, consumer, block_ms=1000, count=1)
            if not resp:
                continue

            for stream_name, messages in resp:
                for msg_id, msg_data in messages:
                    ok = process_one_event(siglip=siglip, reid=reid, stream_name=stream_name, msg_id=msg_id, msg_data=msg_data)
                    if ok:
                        rd.xack(stream_name, group, msg_id)

        except Exception as e:
            print(f"⚠️ Worker loop error: {e}")
            time.sleep(1)
