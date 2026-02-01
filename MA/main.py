import os
import json
import shutil
import time
from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
import redis

# ==========================================
# 1. 설정 (Configuration)
# ==========================================

# Windows 개발 환경용 임시 RAM 디스크 경로 (추후 ImDisk 등으로 마운트 된 드라이브로 변경)
# Z드라이브 루트에 바로 저장하거나, 정리를 위해 폴더 하나를 지정합니다.
RAM_DISK_DIR = "Z:/cctv_events" # os.path.abspath("./temp_ram_disk")

# Redis 설정
REDIS_HOST = "localhost"
REDIS_PORT = 6379
REDIS_DB = 0

# 초기 데이터 TTL (초 단위): AI 모델이 가져가기 전까지 유지되는 시간 (예: 1시간)
INITIAL_TTL = 3600 

app = FastAPI(title="AI CCTV Analysis System")
rd = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

# 저장소 디렉토리가 없으면 생성
os.makedirs(RAM_DISK_DIR, exist_ok=True)


# ==========================================
# 2. 헬퍼 함수
# ==========================================

def save_file_to_disk(file: UploadFile, directory: str, filename: str) -> str:
    """파일을 지정된 디렉토리에 저장하고 절대 경로를 반환합니다."""
    file_path = os.path.join(directory, filename)
    
    # 디렉토리가 없으면 생성 (event_ID별 폴더 등)
    os.makedirs(directory, exist_ok=True)
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    return file_path

# ==========================================
# 3. 메인 API 엔드포인트
# ==========================================

@app.post("/upload-event")
async def upload_event(
    image: UploadFile = File(...),
    video: UploadFile = File(...),
    metadata: str = Form(...)  # JSON 문자열로 받음
):
    try:
        # 1. 메타데이터 파싱
        try:
            meta_dict = json.loads(metadata)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON format in metadata")

        # 2. 고유 키(event_uid) 생성 로직: cctv_id + event_id
        cctv_id = meta_dict.get("cctv_id")
        event_id = meta_dict.get("event_id")
        
        if not cctv_id or not event_id:
            raise HTTPException(status_code=400, detail="metadata must contain 'cctv_id' and 'event_id'")
            
        event_uid = f"{cctv_id}_{event_id}"
        redis_key = f"task:{event_uid}"

        # 3. 파일 저장 (RAM Disk 경로)
        # 관리를 위해 event_uid 폴더 안에 저장하는 것을 추천합니다.
        save_dir = os.path.join(RAM_DISK_DIR, event_uid)
        
        # 파일명 충돌 방지 및 식별을 위해 원래 파일명 사용 혹은 지정된 포맷 사용
        img_save_path = save_file_to_disk(image, save_dir, f"image_{image.filename}")
        video_save_path = save_file_to_disk(video, save_dir, f"video_{video.filename}")

        # 4. Redis HSET 저장 (메타데이터 + 파일경로)
        # Redis에 저장할 데이터 구성
        redis_data = {
            "metadata": json.dumps(meta_dict), # 원본 JSON은 문자열로 저장
            "img_path": img_save_path,
            "video_path": video_save_path,
            "status": "pending",               # 처리 상태
            "created_at": time.time()
        }
        
        # HSET으로 저장
        rd.hset(redis_key, mapping=redis_data)
        
        # 초기 TTL 설정 (AI 모델이 처리하지 못하고 죽었을 경우 자동 삭제를 위해)
        rd.expire(redis_key, INITIAL_TTL)

        # 5. 작업 큐(Queue) 등록 (우선순위 로직)
        # 메타데이터에 'is_realtime' 혹은 'priority' 필드가 있다고 가정
        # 필드가 없으면 기본적으로 'realtime'으로 처리하거나 'past'로 처리 (여기선 예시로 realtime 우선)
        
        is_realtime = meta_dict.get("is_realtime", True) # 기본값 True 가정
        
        if is_realtime:
            # 실시간 큐에 넣기
            rd.lpush("queue:realtime", event_uid)
            queue_name = "realtime"
        else:
            # 과거 데이터 큐에 넣기
            rd.lpush("queue:past", event_uid)
            queue_name = "past"

        return {
            "status": "success",
            "event_uid": event_uid,
            "queue": queue_name,
            "message": "Data saved to RAM disk and task queued."
        }

    except Exception as e:
        # 에러 발생 시 파일 정리 로직이 필요할 수 있음
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    # 개발용 서버 실행
    uvicorn.run(app, host="0.0.0.0", port=8000)