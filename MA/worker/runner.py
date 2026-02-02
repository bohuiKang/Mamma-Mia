import time

from siglip import SigLIPFilter
from reid import ReIDExtractor
from config import settings  # 설정 불러오기

from worker.stream_group import read_one_with_priority
from worker.worker_pipeline import process_one_message

def start_worker():
    # 1) 모델 초기화 (프로세스 시작 시 1회)
    siglip = SigLIPFilter(settings.SIGLIP_MODEL_PATH, device_id=0)
    reid = ReIDExtractor(settings.REID_WEIGHTS_PATH)

    STREAM_REALTIME = "stream:task:realtime"
    STREAM_PAST = "stream:task:past"

    # Stream ID 초기화: "$"는 "지금부터 들어오는 신규 메시지만"
    last_ids = {STREAM_REALTIME: "$", STREAM_PAST: "$"}

    print("🚀 AI Worker Started (Stream Mode with JSON BBox Cropping)...")

    while True:
        try:
            # 2) Redis Stream 읽기 (우선순위: realtime -> past)
            streams = read_one_with_priority(STREAM_REALTIME, STREAM_PAST, last_ids)
            if not streams:
                continue

            for stream_name, messages in streams:
                # 이번에 읽은 마지막 메시지 id로 갱신
                last_ids[stream_name] = messages[-1][0]

                for msg_id, msg_data in messages:
                    process_one_message(
                        siglip=siglip,
                        reid=reid,
                        stream_name=stream_name,
                        stream_realtime=STREAM_REALTIME,
                        msg_id=msg_id,
                        msg_data=msg_data,
                    )

        except Exception as e:
            print(f"⚠️ Worker Error: {e}")
            time.sleep(1)
