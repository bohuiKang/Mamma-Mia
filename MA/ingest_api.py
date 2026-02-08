import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

import aiofiles
import aiofiles.os
import redis.asyncio as redis
from fastapi import FastAPI, APIRouter, UploadFile, File, Form, HTTPException, Depends, Header, BackgroundTasks, Request

# 상대 경로 임포트를 위해 경로 추가
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))

from MA.backend_utils import send_completion_signal

# --- 로깅 설정 (중앙에서 관리되므로 getLogger만 사용) ---
logger = logging.getLogger(__name__)
# 디버그 레벨 로깅을 원할 경우 아래 주석 해제
# logger.setLevel(logging.DEBUG)


# --- Configuration ---
STORAGE_BASE_PATH = Path(os.getenv("MAMIA_STORAGE_PATH", Path(__file__).resolve().parents[1] / "storage"))
REDIS_URL = os.getenv("MAMIA_REDIS_URL", "redis://localhost:6379")

# Redis 클라이언트 인스턴스
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

# API 라우터 설정
router = APIRouter()


async def get_redis():
    """Dependency to get Redis client."""
    return redis_client


@router.post("/ingest", status_code=202)
async def ingest_event(
    background_tasks: BackgroundTasks,
    request: Request, # Added Request parameter
    thumbnail_image: UploadFile = File(..., description="원본 썸네일 이미지 파일"),
    clip_video: UploadFile = File(..., description="클립 비디오 파일"),
    meta_json: str = Form(..., description="JSON 형식의 메타데이터"),
    authorization: str = Header(..., description="Authorization Bearer Token"),
    r: redis.Redis = Depends(get_redis),
):
    """
    Edge CCTV로부터 이미지, 비디오, 메타데이터를 수신하여 처리하는 엔드포인트.
    """
    logger.warning("--- Ingest API Request Received ---")
    logger.warning(f"Headers: {request.headers}")
    # body needs to be read asynchronously and can only be read once
    try:
        body = await request.body()
        logger.warning(f"Raw Body (truncated): {body[:500]}...") # Truncate for logging
    except Exception as e:
        logger.warning(f"Could not read request body: {e}")
    logger.warning("---------------------------------")


    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Valid Authorization Bearer Token is required")
    
    token = authorization.split("Bearer ")[1]

    try:
        meta = json.loads(meta_json)
        # 필수 메타데이터 검증
        required_keys = ["cctv_id", "event_id", "search_id", "raw_text", "priority", "bbox"]
        if not all(key in meta for key in required_keys):
            raise HTTPException(status_code=400, detail=f"Missing required metadata keys: {required_keys}")
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON format for metadata.")

    logger.warning(f"[Ingest] Received meta: {meta_json}")

    # --- 1. 파일 저장 경로 및 이름 설정 ---
    cctv_id = meta["cctv_id"]
    event_id = meta["event_id"]
    search_id = meta["search_id"]
    priority = int(meta["priority"])
    pk = f"{search_id}_{cctv_id}_{event_id}" # This is the event_uid
    
    date_str = datetime.now().strftime("%Y-%m-%d")
    save_dir = STORAGE_BASE_PATH / date_str / str(priority)
    
    logger.warning(f"[Ingest:{pk}] Attempting to create directory: {save_dir}")
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, lambda: save_dir.mkdir(parents=True, exist_ok=True))
    logger.warning(f"[Ingest:{pk}] Directory creation successful (or already exists).")
    
    img_extension = Path(thumbnail_image.filename).suffix
    vid_extension = Path(clip_video.filename).suffix
    img_save_path = save_dir / f"{pk}{img_extension}"
    vid_save_path = save_dir / f"{pk}{vid_extension}"

    logger.warning(f"[Ingest:{pk}] Image save path: {img_save_path}")
    logger.warning(f"[Ingest:{pk}] Video save path: {vid_save_path}")

    # --- 2. 비동기 파일 저장 ---
    try:
        async def save_file(file: UploadFile, path: Path):
            async with aiofiles.open(path, "wb") as f:
                content = await file.read()
                await f.write(content)

        await asyncio.gather(
            save_file(thumbnail_image, img_save_path),
            save_file(clip_video, vid_save_path)
        )
        logger.warning(f"[Ingest:{pk}] Files saved successfully. Image: {img_save_path}, Video: {vid_save_path}")

    except Exception as e:
        logger.error(f"[Ingest:{pk}] File saving failed: {e}")
        raise HTTPException(status_code=500, detail=f"File saving failed: {e}")
    finally:
        await thumbnail_image.close()
        await clip_video.close()

    # --- 3. Redis에 이벤트 데이터 저장 (Hash) ---
    event_key = f"event:{pk}"
    event_data = {
        "event_uid": pk,
        "search_id": meta["search_id"],
        "cctv_id": cctv_id,
        "event_id": event_id,
        "raw_text": meta["raw_text"],
        "priority": str(priority),
        "bbox": json.dumps(meta["bbox"]),
        "img_path": str(img_save_path),
        "vid_path": str(vid_save_path),
        "complete": "1" if meta.get("complete") is True else "0",
    }
    
    optional_fields = ["edge_score", "clip_start_time", "clip_end_time", "duration_sec"]
    for field in optional_fields:
        if meta.get(field) is not None:
            event_data[field] = meta[field]

    try:
        await r.hset(event_key, mapping=event_data)
        await r.expire(event_key, int(os.getenv("EVENT_PROCESSING_TTL_SEC", 3600)))
        logger.debug(f"[Ingest:{pk}] Event data saved to Redis Hash '{event_key}':\n{json.dumps(event_data, indent=2)}")

    except Exception as e:
        logger.error(f"[Ingest:{pk}] Failed to save event data to Redis Hash. Error: {e}")
        try:
            await aiofiles.os.remove(img_save_path)
            await aiofiles.os.remove(vid_save_path)
        except OSError as E:
            logger.warning(f"[Ingest:{pk}] Rollback of files failed. Error: {E}")
        raise HTTPException(status_code=500, detail="Failed to save event data after saving files.")


    # --- 4. Redis Stream 작업 추가 (XADD) ---
    stream_key = "stream:event:realtime" if priority == 1 else "stream:event:past"
    stream_message = {
        "event_uid": pk,
        "auth_key": token,
        "search_id": meta["search_id"],
    }
    
    try:
        await r.xadd(stream_key, stream_message)
        logger.info(f"[Ingest:{pk}] Message pushed to Redis Stream '{stream_key}': {stream_message}")
    except Exception as e:
        logger.error(f"[Ingest:{pk}] Failed to add event to Redis Stream. Rolling back. Error: {e}")
        try:
            await aiofiles.os.remove(img_save_path)
            await aiofiles.os.remove(vid_save_path)
            await r.delete(event_key)
        except OSError as E:
            logger.warning(f"[Ingest:{pk}] Rollback of files and Redis Hash failed. Error: {E}")
        raise HTTPException(status_code=500, detail="Failed to queue event after saving data.")

    return {"status": "accepted", "pk": pk}


# --- FastAPI 앱 생성 및 라우터 포함 ---
app = FastAPI(title="Mamma-Mia Ingestion API")
app.include_router(router, prefix="/api/v1")


@app.on_event("startup")
async def startup_event():
    # 앱 시작 시 Redis 연결 확인
    try:
        await redis_client.ping()
        logger.info("Successfully connected to Redis.")
    except Exception as e:
        logger.error(f"Could not connect to Redis: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    # 앱 종료 시 Redis 연결 종료
    await redis_client.close()


if __name__ == "__main__":
    import uvicorn
    # uvicorn MA.ingest_api:app --host 0.0.0.0 --port 8001 --reload
    uvicorn.run(app, host="0.0.0.0", port=8001)


