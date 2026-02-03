import asyncio
import httpx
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
        
        total_cctvs = len(eval(total_cctvs_bytes.decode()))

        # 모든 CCTV가 완료되었는지 확인
        if completed_count >= total_cctvs:
            background_tasks.add_task(notify_backend_on_completion, req.search_id)
            return {"status": "all_completed", "message": "All edge devices completed. Checking for finalization."}

        return {"status": "success", "message": f"{completed_count}/{total_cctvs} completed"}

    except Exception as e:
        print(f"[Central] Error at edge_complete: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def notify_backend_on_completion(search_id: str):
    """
    모든 작업 완료 후 백엔드에 알림
    """
    s_rt = getattr(settings, "STREAM_REALTIME", "stream:event:realtime")
    s_past = getattr(settings, "STREAM_PAST", "stream:event:past")
    group = getattr(settings, "STREAM_GROUP", "ai_workers")

    # TODO: 이 URL은 설정 파일로 분리해야 합니다.
    BACKEND_URL = "http://localhost:8000/callback/complete" 

    while True:
        # 1. 스트림에 대기 중인 메시지 확인
        pending_rt = await redis_client.xpending(s_rt, group)
        pending_past = await redis_client.xpending(s_past, group)
        
        # 2. 작업 중인 consumer 확인
        consumers_rt = await redis_client.xinfo_consumers(s_rt, group)
        consumers_past = await redis_client.xinfo_consumers(s_past, group)

        # 3. 백엔드로 전송되지 않은 결과 확인
        # (이 부분은 worker의 구현에 따라 달라질 수 있으므로, 지금은 스트림 상태만 확인)

        # 모든 조건이 충족되면 백엔드에 알림
        if pending_rt['pending'] == 0 and pending_past['pending'] == 0 and not consumers_rt and not consumers_past:
            try:
                backend_url = f"{BACKEND_URL}/callback/complete"
                async with httpx.AsyncClient() as client:
                    await client.post(backend_url, json={"search_id": search_id, "complete": True}, timeout=5.0)
                print(f"[Central] Notified backend for search_id: {search_id}")
                break 
            except Exception as e:
                print(f"[Central] Failed to notify backend: {e}")
                # 실패 시 재시도를 위해 잠시 대기
                await asyncio.sleep(10)
        else:
            # 조건 미충족 시, 잠시 대기 후 다시 확인
            await asyncio.sleep(10)


async def trigger_edge_devices(cctv_ips: List[str], search_data: dict):
    """
    각 엣지 AI(CCTV)의 API를 호출하여 작업을 지시함
    """
    # 검색 시작 시 cctv_ids를 Redis에 저장
    search_key = f"search:{search_data['search_id']}"
    await redis_client.hset(search_key, "cctv_ids", str(cctv_ips))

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
