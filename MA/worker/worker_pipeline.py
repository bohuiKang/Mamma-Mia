import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
import cv2
import aiofiles

# 상대 경로 임포트를 위해 경로 추가
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))

from config import settings
from MA.reid import ReIDExtractor
from MA.query_generator import generate_siglip_query
from .redis_client import rd
from .image_utils import crop_image_from_bytes
from .backend_sender import send_to_backend

# --- Configuration ---
STORAGE_BASE_PATH = Path(os.getenv("MAMIA_STORAGE_PATH", Path(__file__).resolve().parents[2] / "storage"))


async def process_one_event(
    *, siglip, reid, stream_name: str, msg_id: str, msg_data: dict
) -> bool:
    """
    [NEW] 비동기 I/O 기반의 이벤트 처리 파이프라인.
    Stream에서 파일 경로를 받아 이미지를 처리하고, 벡터를 추출하여 백엔드로 전송합니다.

    반환:
      - True: 작업 성공 또는 복구 불가능한 오류로 인한 ACK 처리
      - False: 일시적 오류로 인한 재시도 (ACK 미처리)
    """
    pk = msg_data.get("pk")
    search_id = msg_data.get("search_id")
    raw_text = msg_data.get("raw_text")
    auth_key = msg_data.get("auth_key")
    img_path_str = msg_data.get("img_path")
    vid_path_str = msg_data.get("vid_path")
    bbox_str = msg_data.get("bbox")

    if not all([pk, search_id, raw_text, img_path_str, vid_path_str, bbox_str]):
        print(f"   ⚠️ Missing required data in stream message {msg_id}: {msg_data}")
        return True  # 메시지 데이터가 잘못되었으므로 재시도해도 소용없음

    print(f"\n✅ Task: {pk} (stream={stream_name}, msg_id={msg_id})")

    try:
        # --- 1. 쿼리 생성 및 조회 ---
        search_key = f"search:{search_id}"
        english_query = await rd.hget(search_key, "english_query")
        
        if not english_query:
            print(f"   💬 Generating new query for search_id={search_id}")
            # generate_siglip_query는 동기 함수이므로 executor에서 실행
            loop = asyncio.get_running_loop()
            english_query = await loop.run_in_executor(
                None, generate_siglip_query, raw_text
            )
            await rd.hset(search_key, "english_query", english_query)
            await rd.expire(search_key, 86400) # 24시간 TTL 설정
            print(f"   ✅ Query cached for {search_key} with 24h TTL.")

        # --- 2. 데이터 준비 ---
        img_path = Path(img_path_str)
        vid_path = Path(vid_path_str)
        bbox = json.loads(bbox_str)

        # --- 3. 원본 이미지 비동기 로딩 및 Crop ---
        async with aiofiles.open(img_path, "rb") as f:
            img_binary = await f.read()

        cropped_img_np = crop_image_from_bytes(img_binary, bbox)
        if cropped_img_np is None:
            print(f"   ❌ Cropping failed for {pk}. Discarding.")
            # 파일이 존재하는데 crop 실패한 경우, 재시도는 무의미. ACK 처리.
            # 파일 삭제 로직 추가 가능
            return True

        # --- 4. SigLIP 필터링 ---
        # siglip 객체의 predict가 동기 함수일 수 있으므로 thread-safe하게 호출 필요
        loop = asyncio.get_running_loop()
        siglip_score = await loop.run_in_executor(
            None, siglip.predict, cropped_img_np, english_query
        )
        siglip_score = float(siglip_score)
        print(f"   🔎 SigLIP score={siglip_score:.4f} (th={getattr(settings,'SIGLIP_THRESHOLD',0.3)})")

        if siglip_score < float(getattr(settings, "SIGLIP_THRESHOLD", 0.3)):
            print(f"   ❌ SigLIP score below threshold. Discarding {pk}.")
            # 임계치 미달 시 원본 파일 즉시 삭제
            try:
                os.remove(img_path)
                os.remove(vid_path)
                print(f"   🗑️ Deleted files for {pk} due to low score.")
            except OSError as e:
                print(f"   ⚠️ Error deleting files for {pk}: {e}")
            return True

        # --- 5. ReID 벡터 추출 ---
        # ReIDExtractor.extract_vector는 내부적으로 동기 모델 추론을 수행합니다.
        vector_bytes = await loop.run_in_executor(
            None, reid.extract_vector, cropped_img_np
        )
        if not vector_bytes:
            print(f"   ❌ Feature vector extraction failed for {pk}. Discarding.")
            return True

        # --- 6. 백엔드 전송 ---
        async with aiofiles.open(vid_path, "rb") as f:
            clip_binary = await f.read()
        
        cctv_id, event_id = pk.split('_', 1)
        
        metadata = {
            "cctv_id": cctv_id,
            "event_id": event_id,
            "search_id": search_id,
            "priority": msg_data.get("priority"),
            "edge_score": msg_data.get("edge_score"),
            "clip_start_time": msg_data.get("clip_start_time"),
            "clip_end_time": msg_data.get("clip_end_time"),
            "duration_sec": msg_data.get("duration_sec"),
        }
        
        send_result = await loop.run_in_executor(
            None,
            lambda: send_to_backend(
                auth_key=auth_key,
                metadata=metadata,
                event_uid=pk,
                siglip_score=siglip_score,
                img_binary=img_binary,
                clip_binary=clip_binary,
                feature_vector=vector_bytes,
                ingest_ts_ms=int(msg_id.split('-')[0])
            )
        )
        
        # 백엔드 전송 성공 시 원본 파일 즉시 삭제
        if send_result:
            try:
                os.remove(img_path)
                os.remove(vid_path)
                print(f"   🗑️ Deleted files for {pk} after successful send.")
            except OSError as e:
                print(f"   ⚠️ Error deleting files for {pk} after send: {e}")

        return send_result

    except FileNotFoundError as e:
        print(f"   ❌ File not found for event {pk}: {e}. Discarding.")
        return True # 파일이 없으면 재시도해도 소용없음
    except Exception as e:
        print(f"   ⚠️ Unhandled error processing {pk}: {e}. Retrying...")
        import traceback
        traceback.print_exc()
        return False # 원인 불명 오류는 재시도


