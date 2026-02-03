import asyncio
import httpx
import json
import time
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import List
from contextlib import asynccontextmanager
import redis.asyncio as redis

from query_generator import generate_siglip_query
from config import settings

redis_client = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    ✅ 요구사항 반영:
    - 실제 추론은 worker.py만 담당
    - main.py의 process_streams/handle_task는 제거
    - main.py는 검색 요청 수신 + search:{id} 저장 + edge 트리거만 수행
    """
    global redis_client
    redis_client = redis.from_url(settings.REDIS_URL, decode_responses=False)
    try:
        yield
    finally:
        await redis_client.close()

app = FastAPI(lifespan=lifespan)

class SearchRequest(BaseModel):
    search_id: str
    raw_text: str
    request_time: str
    search_start_time: str
    search_end_time: str
    cctv_ids: List[str]

@app.post("/api/search/start")
async def start_search(req: SearchRequest, background_tasks: BackgroundTasks):
    """
    백엔드로부터 미아 신고 접수 -> 쿼리 변환 -> Redis 저장 -> 엣지에 명령 전송
    """
    try:
        # 1) 한글 -> 영어 SigLIP 쿼리 변환 (동기 함수)
        #    NOTE: 호출 시간이 길면 async로 감싸는 개선 가능(요구사항에는 없으므로 유지)
        english_query = generate_siglip_query(req.raw_text)
        print(f"[Central] Query Generated: {english_query}")

        # 2) Redis에 검색 정보 저장
        #    운영 정책:
        #    - 전체 시스템에서 동시에 활성 search 는 1개
        #    - search:{search_id} 는 1일 보관(TTL)
        active_key = settings.ACTIVE_SEARCH_KEY
        old_search_id = await redis_client.get(active_key)
        if old_search_id:
            if isinstance(old_search_id, (bytes, bytearray)):
                old_search_id = old_search_id.decode("utf-8", errors="ignore")
            else:
                old_search_id = str(old_search_id)

            # ✅ 새로운 search_id가 오면 이전 search:{id} 는 즉시 삭제
            if old_search_id and old_search_id != req.search_id:
                await redis_client.delete(f"search:{old_search_id}")

        # ✅ 현재 search_id 를 활성 search로 기록
        await redis_client.set(active_key, req.search_id)

        key = f"search:{req.search_id}"
        async with redis_client.pipeline() as pipe:
            await pipe.hset(key, mapping={
                "raw_text": req.raw_text,
                "english_query": english_query,
                "start_time": req.search_start_time,
                "end_time": req.search_end_time,
            })
            await pipe.expire(key, settings.SEARCH_TTL_SEC)
            await pipe.execute()

        # 3) 엣지 트리거는 background task로 수행
        background_tasks.add_task(trigger_edge_devices, req.cctv_ids, req.model_dump())

        return {"status": "success", "message": "Search initiated", "english_query": english_query}

    except Exception as e:
        print(f"[Central] Error starting search: {e}")
        raise HTTPException(status_code=500, detail=str(e))

class EdgeCompletionRequest(BaseModel):
    search_id: str
    complete: bool

@app.post("/api/search/edge-complete")
async def edge_complete(req: EdgeCompletionRequest, background_tasks: BackgroundTasks):
    """
    엣지 AI로부터 탐색 완료 신호 수신
    """
    if not req.complete:
        return {"status": "ignored", "message": "still processing"}

    try:
        # search_id에 대한 완료 카운터 증가
        counter_key = f"search_counters:{req.search_id}"
        completed_count = await redis_client.hincrby(counter_key, "completed_cctvs", 1)

        # TTL 설정 (예: 1일)
        await redis_client.expire(counter_key, settings.SEARCH_TTL_SEC)

        # 전체 CCTV 수 가져오기
        search_key = f"search:{req.search_id}"
        total_cctvs_bytes = await redis_client.hget(search_key, "cctv_ids")
        if not total_cctvs_bytes:
            raise HTTPException(status_code=404, detail="Search ID not found or cctv_ids not set")
        
        total_cctvs = len(json.loads(total_cctvs_bytes.decode("utf-8")))

        # 모든 CCTV가 완료되었는지 확인
        if completed_count >= total_cctvs:
            # 알림 프로세스가 중복 실행되지 않도록 lock 설정 (set if not exist)
            lock_key = f"notification_lock:{req.search_id}"
            is_locked = await redis_client.setnx(lock_key, "true")

            if is_locked:
                # lock이 성공적으로 설정된 경우에만 background task 추가
                await redis_client.expire(lock_key, 3600) # lock 키에 타임아웃 설정
                background_tasks.add_task(notify_backend_on_completion, req.search_id)
                return {"status": "all_completed", "message": "All edge devices completed. Notification task initiated."}
            else:
                # 이미 다른 요청에 의해 알림 프로세스가 진행 중
                return {"status": "all_completed", "message": "All edge devices completed. Notification task is already in progress."}

        return {"status": "success", "message": f"{completed_count}/{total_cctvs} completed"}

    except Exception as e:
        print(f"[Central] Error at edge_complete: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def notify_backend_on_completion(search_id: str):
    """
    모든 작업 완료 후 백엔드에 알림 (타임아웃 및 중복 방지 기능 추가)
    """
    lock_key = f"notification_lock:{search_id}"
    start_time = time.time()
    timeout_seconds = 3600  # 1시간 타임아웃

    s_rt = getattr(settings, "STREAM_REALTIME", "stream:event:realtime")
    s_past = getattr(settings, "STREAM_PAST", "stream:event:past")
    group = getattr(settings, "STREAM_GROUP", "ai_workers")

    # TODO: 이 URL은 설정 파일로 분리해야 합니다.
    BACKEND_URL = "http://localhost:8000"

    try:
        while True:
            # 타임아웃 확인
            if time.time() - start_time > timeout_seconds:
                print(f"[Central] Notification task for search_id: {search_id} timed out.")
                break

            # 1. 스트림에 대기 중인 메시지 확인
            pending_rt = await redis_client.xpending_summary(s_rt, group)
            pending_past = await redis_client.xpending_summary(s_past, group)
            
            is_stream_empty = pending_rt['pending'] == 0 and pending_past['pending'] == 0
            
            # 2. 작업 중인 consumer가 있는지 확인 (pending 메시지가 0이고, consumer의 idle 시간이 오래되었다면 작업이 없다고 간주)
            #   xinfo_consumers는 idle 시간을 밀리초 단위로 반환
            idle_threshold_ms = 30000 # 30초 이상 idle 상태면 작업이 없다고 가정
            
            async def get_active_consumers(stream, group):
                consumers = await redis_client.xinfo_consumers(stream, group)
                return [c for c in consumers if c['idle'] < idle_threshold_ms]

            active_consumers_rt = await get_active_consumers(s_rt, group)
            active_consumers_past = await get_active_consumers(s_past, group)

            is_worker_idle = not active_consumers_rt and not active_consumers_past

            # 모든 조건이 충족되면 백엔드에 알림
            if is_stream_empty and is_worker_idle:
                try:
                    backend_url = f"{BACKEND_URL}/callback/complete"
                    async with httpx.AsyncClient() as client:
                        await client.post(backend_url, json={"search_id": search_id, "complete": True}, timeout=10.0)
                    print(f"[Central] Notified backend for search_id: {search_id}")
                    break  # 성공적으로 알림 후 루프 종료
                except Exception as e:
                    print(f"[Central] Failed to notify backend for {search_id}: {e}. Retrying...")
                    await asyncio.sleep(10) # 실패 시 잠시 후 재시도
            else:
                # 조건 미충족 시, 잠시 대기 후 다시 확인
                await asyncio.sleep(15)
    finally:
        # 루프가 종료되면 (성공, 타임아웃 등) lock 키를 삭제
        await redis_client.delete(lock_key)
        print(f"[Central] Notification lock released for search_id: {search_id}")


async def trigger_edge_devices(cctv_ips: List[str], search_data: dict):
    """
    각 엣지 AI(CCTV)의 API를 호출하여 작업을 지시함
    """
    # 검색 시작 시 cctv_ids를 Redis에 저장
    search_key = f"search:{search_data['search_id']}"
    await redis_client.hset(search_key, "cctv_ids", json.dumps(cctv_ips))

    async with httpx.AsyncClient() as client:
        tasks = []
        for ip in cctv_ips:
            url = f"http://{ip}:{settings.EDGE_PORT}/start"
            payload = {
                "search_id": search_data["search_id"],
                "raw_text": search_data["raw_text"],
                "times": {
                    "start": search_data["search_start_time"],
                    "end": search_data["search_end_time"],
                },
            }
            print(f"[Central] Triggering Edge: {ip}")
            tasks.append(client.post(url, json=payload, timeout=2.0))

        await asyncio.gather(*tasks, return_exceptions=True)
