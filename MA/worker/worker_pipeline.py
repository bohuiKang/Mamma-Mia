import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path
import cv2
import aiofiles
from concurrent.futures import ThreadPoolExecutor

# 상대 경로 임포트를 위해 경로 추가
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))

from MA.config import settings
from MA.reid import ReIDExtractor
from MA.query_generator import generate_siglip_query
from . import redis_client # Access redis_client.rd
from .image_utils import crop_image_from_bytes
from .backend_sender import send_to_backend
from MA.backend_utils import send_completion_signal

# --- 로깅 설정 (중앙에서 관리되므로 getLogger만 사용) ---
logger = logging.getLogger(__name__)
# 디버그 레벨 로깅을 원할 경우 아래 주석 해제
# logger.setLevel(logging.DEBUG)

# --- ThreadPoolExecutor (NEW) ---
# I/O-bound 및 CPU-bound 동기 작업을 위한 전용 스레드 풀
executor = ThreadPoolExecutor(max_workers=30)


# --- Configuration ---
STORAGE_BASE_PATH = Path(os.getenv("MAMIA_STORAGE_PATH", Path(__file__).resolve().parents[2] / "storage"))


async def process_one_event(
    *, siglip, reid, stream_name: str, msg_id: str, msg_data: dict
) -> bool:
    """
    [MODIFIED] 비동기 I/O 기반의 이벤트 처리 파이프라인.
    Stream에서 event_uid를 받아 Redis Hash에서 전체 데이터를 조회하여 처리합니다.

    반환:
      - True: 작업 성공 또는 복구 불가능한 오류로 인한 ACK 처리
      - False: 일시적 오류로 인한 재시도 (ACK 미처리)
    """
    event_uid = msg_data.get("event_uid")
    auth_key = msg_data.get("auth_key")
    search_id = msg_data.get("search_id")

    if not all([event_uid, auth_key, search_id]):
        logger.warning(f"Missing event_uid, auth_key, or search_id in stream message {msg_id}: {msg_data}. Discarding.")
        return True # 필수 데이터 없으면 재시도 무의미

    logger.info(f"▶️ [Task:{event_uid}] Received from stream '{stream_name}' (msg_id={msg_id})")

    try:
        # --- 1. Redis Hash에서 이벤트 데이터 조회 ---
        event_key = f"event:{event_uid}"
        event_data = await redis_client.rd.hgetall(event_key)

        if not event_data:
            logger.error(f"[Task:{event_uid}] Event data not found in Redis Hash for key '{event_key}'. Discarding.")
            return True
        logger.debug(f"[Task:{event_uid}] Fetched data from Redis Hash '{event_key}':\n{json.dumps(event_data, indent=2)}")


        # --- 2. 쿼리 생성 및 조회 ---
        raw_text = event_data.get("raw_text")
        search_key = f"search:{search_id}"
        english_query = await redis_client.rd.hget(search_key, "english_query")
        
        if not english_query and raw_text:
            logger.info(f"[Task:{event_uid}] Generating new query for search_id={search_id}")
            loop = asyncio.get_running_loop()
            english_query = await loop.run_in_executor(
                executor, generate_siglip_query, raw_text
            )
            await redis_client.rd.hset(search_key, "english_query", english_query)
            await redis_client.rd.expire(search_key, 86400)
            logger.info(f"[Task:{event_uid}] Query cached for '{search_key}' with 24h TTL.")

        # --- 3. 데이터 준비 ---
        img_path_str = event_data.get("img_path")
        vid_path_str = event_data.get("vid_path")
        bbox_str = event_data.get("bbox")
        
        if not all([img_path_str, vid_path_str, bbox_str]):
            logger.error(f"[Task:{event_uid}] Missing file path or bbox in event data. Discarding.")
            return True
            
        img_path = Path(img_path_str)
        vid_path = Path(vid_path_str)
        bbox = json.loads(bbox_str)  

        # --- 4. 원본 이미지 비동기 로딩 및 Crop ---
        async with aiofiles.open(img_path, "rb") as f:
            img_binary = await f.read()

        cropped_img_np = crop_image_from_bytes(img_binary, bbox)
        if cropped_img_np is None:
            logger.error(f"[Task:{event_uid}] Cropping failed. Discarding.")
            return True

        # --- 5. SigLIP 필터링 ---
        logger.info(f"[Task:{event_uid}] Running SigLIP filtering...")
        loop = asyncio.get_running_loop()
        siglip_score = await loop.run_in_executor(
            executor, siglip.predict, cropped_img_np, english_query
        )
        siglip_score = float(siglip_score)
        current_threshold = float(getattr(settings, "SIGLIP_THRESHOLD", 0.3))
        logger.info(f"[Task:{event_uid}] SigLIP score={siglip_score:.4f} (Threshold={current_threshold:.4f})")

        if siglip_score < current_threshold:
            logger.info(f"[Task:{event_uid}] SigLIP score below threshold. Discarding.")
            try:
                os.remove(img_path)
                os.remove(vid_path)
                logger.info(f"[Task:{event_uid}] Deleted files due to low score: {img_path}, {vid_path}")
            except OSError as e:
                logger.warning(f"[Task:{event_uid}] Error deleting files: {e}")
            return True

        # --- 6. ReID 벡터 추출 ---
        logger.info(f"[Task:{event_uid}] Running ReID feature extraction...")
        vector_bytes = await loop.run_in_executor(
            executor, reid.extract_vector, cropped_img_np
        )
        if not vector_bytes:
            logger.error(f"[Task:{event_uid}] Feature vector extraction failed. Discarding.")
            return True
        logger.info(f"[Task:{event_uid}] ReID feature extraction complete.")

        # --- 7. 백엔드 전송 ---
        async with aiofiles.open(vid_path, "rb") as f:
            clip_binary = await f.read()
        
        send_result = await loop.run_in_executor(
            executor,
            lambda: send_to_backend(
                auth_token=auth_key,
                metadata=event_data,
                event_uid=event_uid,
                siglip_score=siglip_score,
                img_binary=img_binary,
                clip_binary=clip_binary,
                feature_vector=vector_bytes,
                ingest_ts_ms=int(msg_id.split('-')[0])
            )
        )
        
        # --- 8. 후속 처리 ---
        if send_result:
            await redis_client.rd.sadd("set:files:processed", str(img_path), str(vid_path))
            logger.info(f"[Task:{event_uid}] Marked files for deletion after successful send.")
            
            # 'complete' 플래그 확인 및 신호 전송
            if event_data.get("complete") == "1":
                cctv_id = event_data.get("cctv_id")
                logger.info(f"[Task:{event_uid}] 'complete' flag is set. Sending completion signal for cctv '{cctv_id}'.")
                await loop.run_in_executor(
                    executor,
                    lambda: send_completion_signal(
                        search_id=search_id,
                        cctv_id=cctv_id,
                        auth_token=auth_key
                    )
                )
        
        return send_result

    except FileNotFoundError as e:
        logger.error(f"[Task:{event_uid}] File not found: {e}. Discarding.")
        return True
    except Exception as e:
        logger.error(f"[Task:{event_uid}] Unhandled error processing event: {e}", exc_info=True)
        return False