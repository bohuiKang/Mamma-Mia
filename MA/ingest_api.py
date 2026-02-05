import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

import aiofiles
import redis.asyncio as redis
from fastapi import FastAPI, APIRouter, UploadFile, File, Form, HTTPException, Depends, Header, BackgroundTasks

# 상대 경로 임포트를 위해 경로 추가
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))

from MA.backend_utils import send_completion_signal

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
    thumbnail_image: UploadFile = File(..., description="원본 썸네일 이미지 파일"),
    clip_video: UploadFile = File(..., description="클립 비디오 파일"),
    meta_json: str = Form(..., description="JSON 형식의 메타데이터"),
    auth_key: str = Header(None, description="SHA-256 Auth Key"),
    r: redis.Redis = Depends(get_redis),
):
    """
    Edge CCTV로부터 이미지, 비디오, 메타데이터를 수신하여 처리하는 엔드포인트.
    """
    try:
        meta = json.loads(meta_json)
        # 필수 메타데이터 검증
        required_keys = ["cctv_id", "event_id", "search_id", "raw_text", "priority", "bbox"]
        if not all(key in meta for key in required_keys):
            raise HTTPException(status_code=400, detail=f"Missing required metadata keys: {required_keys}")
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON format for metadata.")

    search_id = meta["search_id"]
    cctv_id = meta["cctv_id"]

    # [NEW] 'complete' 신호 처리
    if meta.get('complete') is True:
        background_tasks.add_task(send_completion_signal, search_id=search_id, cctv_id=cctv_id)
        # 완료 신호만 보내고, 해당 이벤트는 큐에 넣지 않고 종료.
        return {"status": "completion signal accepted"}

    # --- 1. 파일 저장 경로 및 이름 설정 ---
    event_id = meta["event_id"]
    priority = meta["priority"]
    pk = f"{cctv_id}_{event_id}"
    
    date_str = datetime.now().strftime("%Y-%m-%d")
    save_dir = STORAGE_BASE_PATH / date_str / str(priority)
    
    # aiofiles는 비동기 mkdir를 직접 지원하지 않으므로, 동기 함수를 executor에서 실행
    # FastAPI의 의존성 주입 시스템이 스레드 풀에서 동기 함수를 실행해줌
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, lambda: save_dir.mkdir(parents=True, exist_ok=True))
    
    img_extension = Path(thumbnail_image.filename).suffix
    vid_extension = Path(clip_video.filename).suffix
    img_save_path = save_dir / f"{pk}{img_extension}"
    vid_save_path = save_dir / f"{pk}{vid_extension}"

    # --- 2. 비동기 파일 저장 ---
    try:
        async def save_file(file: UploadFile, path: Path):
            async with aiofiles.open(path, "wb") as f:
                content = await file.read()
                await f.write(content)

        # 두 파일 저장을 동시에 실행
        await asyncio.gather(
            save_file(thumbnail_image, img_save_path),
            save_file(clip_video, vid_save_path)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File saving failed: {e}")
    finally:
        await thumbnail_image.close()
        await clip_video.close()

    # --- 3. Redis Stream 작업 추가 (XADD) ---
    stream_key = "stream:event:realtime" if priority == 1 else "stream:event:past"
    stream_message = {
        "pk": pk,
        "search_id": search_id,
        "auth_key": auth_key,
        "raw_text": meta["raw_text"],
        "img_path": str(img_save_path),
        "vid_path": str(vid_save_path),
        "bbox": json.dumps(meta["bbox"]),
        "priority": str(priority),
    }
    
    # [NEW] Optional 필드 추가
    optional_fields = ["edge_score", "clip_start_time", "clip_end_time", "duration_sec"]
    for field in optional_fields:
        if meta.get(field) is not None:
            stream_message[field] = meta[field]
    
    try:
        await r.xadd(stream_key, stream_message)
    except Exception as e:
        # Redis 작업 실패 시 저장했던 파일 롤백 (삭제)
        print(f"   ❌ Failed to add event to Redis Stream. Rolling back file save for {pk}. Error: {e}")
        try:
            os.remove(img_save_path)
            os.remove(vid_save_path)
        except OSError as E:
            print(f"   ⚠️ Rollback failed for {pk}. Error: {E}")
        # 클라이언트에게 최종 실패를 알림
        raise HTTPException(status_code=500, detail="Failed to queue event after saving files.")

    return {"status": "accepted", "pk": pk}


# --- FastAPI 앱 생성 및 라우터 포함 ---
app = FastAPI(title="Mamma-Mia Ingestion API")
app.include_router(router, prefix="/api/v1")


@app.on_event("startup")
async def startup_event():
    # 앱 시작 시 Redis 연결 확인
    try:
        await redis_client.ping()
        print("Successfully connected to Redis.")
    except Exception as e:
        print(f"Could not connect to Redis: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    # 앱 종료 시 Redis 연결 종료
    await redis_client.close()


if __name__ == "__main__":
    import uvicorn
    # uvicorn MA.ingest_api:app --host 0.0.0.0 --port 8001 --reload
    uvicorn.run(app, host="0.0.0.0", port=8001)

