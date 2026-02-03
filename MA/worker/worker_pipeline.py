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
from .redis_client import rd
from .image_utils import crop_image_from_bytes
from .backend_sender import send_to_backend

# --- Configuration ---
STORAGE_BASE_PATH = Path(os.getenv("MAMIA_STORAGE_PATH", Path(__file__).resolve().parents[2] / "storage"))

# ReIDExtractor는 모델 로딩에 시간이 걸리므로, 워커 시작 시 한 번만 초기화하는 것이 이상적입니다.
# 여기서는 간단하게 전역 변수로 선언하지만, 실제로는 애플리케이션 컨텍스트에 저장하는 것이 좋습니다.
# TODO: 모델 경로를 설정 파일(settings)에서 불러오도록 수정 필요
model_path = Path(__file__).resolve().parents[2] / "models" / "osnet_reid" / "model.pth"
reid_extractor = ReIDExtractor(weights_path=str(model_path))


async def process_one_event(
    *, siglip, stream_name: str, msg_id: str, msg_data: dict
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
    img_path_str = msg_data.get("img_path")
    vid_path_str = msg_data.get("vid_path")
    bbox_str = msg_data.get("bbox")

    if not all([pk, search_id, img_path_str, vid_path_str, bbox_str]):
        print(f"   ⚠️ Missing required data in stream message {msg_id}: {msg_data}")
        return True  # 메시지 데이터가 잘못되었으므로 재시도해도 소용없음

    print(f"\n✅ Task: {pk} (stream={stream_name}, msg_id={msg_id})")

    try:
        # --- 1. 데이터 조회 및 준비 ---
        search_key = f"search:{search_id}"
        english_query = await rd.hget(search_key, "english_query")
        if not english_query:
            print(f"   ⚠️ Query missing for search_id={search_id}. Retrying...")
            return False  # 쿼리가 아직 없을 수 있으므로 재시도

        img_path = Path(img_path_str)
        vid_path = Path(vid_path_str)
        bbox = json.loads(bbox_str)

        # --- 2. 원본 이미지 비동기 로딩 및 Crop ---
        async with aiofiles.open(img_path, "rb") as f:
            img_binary = await f.read()

        cropped_img_np = crop_image_from_bytes(img_binary, bbox)
        if cropped_img_np is None:
            print(f"   ❌ Cropping failed for {pk}. Discarding.")
            return True

        # --- 3. SigLIP 필터링 ---
        # siglip 객체의 get_score가 동기 함수일 수 있으므로 thread-safe하게 호출 필요
        # 여기서는 기존 구조를 따라 직접 호출합니다.
        siglip_score = float(siglip.get_score(cropped_img_np, english_query))
        print(f"   🔎 SigLIP score={siglip_score:.4f} (th={getattr(settings,'SIGLIP_THRESHOLD',0.3)})")

        if siglip_score < float(getattr(settings, "SIGLIP_THRESHOLD", 0.3)):
            print(f"   ❌ SigLIP score below threshold. Discarding {pk}.")
            # 원본 파일은 그대로 두고 메시지만 처리 완료(ACK)
            return True

        # --- 4. Crop 이미지 저장 ---
        date_str = datetime.now().strftime("%Y-%m-%d")
        crops_dir = STORAGE_BASE_PATH / date_str / "crops"
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, lambda: crops_dir.mkdir(parents=True, exist_ok=True))
        
        crop_save_path = crops_dir / f"{pk}_crop.jpg"
        # cv2.imencode는 동기 함수지만 매우 빠르므로 비동기 전환의 이점이 적음
        _, cropped_img_bytes = cv2.imencode(".jpg", cropped_img_np)
        
        async with aiofiles.open(crop_save_path, "wb") as f:
            await f.write(cropped_img_bytes)

        # --- 5. ReID 벡터 추출 ---
        # ReIDExtractor.extract_vector는 내부적으로 동기 모델 추론을 수행합니다.
        vector_bytes = reid_extractor.extract_vector(cropped_img_np)
        if not vector_bytes:
            print(f"   ❌ Feature vector extraction failed for {pk}. Discarding.")
            return True

        # --- 6. 백엔드 전송을 위한 데이터 로딩 및 전송 ---
        async with aiofiles.open(vid_path, "rb") as f:
            clip_binary = await f.read()

        metadata = {
            "cctv_id": pk.split('_')[0],
            "search_id": search_id,
            "priority": msg_data.get("priority"),
            # clip_start_time 등 추가 메타데이터가 필요하면 ingest_api에서 stream에 추가해야 함
        }

        print(f"   🚀 Sending to backend: {pk}")
        # send_to_backend은 동기(requests)이므로 executor에서 실행
        send_result = await loop.run_in_executor(
            None,
            lambda: send_to_backend(
                metadata=metadata,
                event_uid=pk,
                siglip_score=siglip_score,
                img_binary=img_binary,  # 원본 썸네일 전송
                clip_binary=clip_binary,
                feature_vector=vector_bytes,  # 추출된 벡터 추가
                ingest_ts_ms=int(msg_id.split('-')[0]) # stream ID에서 타임스탬프 추출
            )
        )
        
        return send_result

    except FileNotFoundError as e:
        print(f"   ❌ File not found for event {pk}: {e}. Discarding.")
        return True # 파일이 없으면 재시도해도 소용없음
    except Exception as e:
        print(f"   ⚠️ Unhandled error processing {pk}: {e}. Retrying...")
        return False # 원인 불명 오류는 재시도
