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

async def trigger_edge_devices(cctv_ips: List[str], search_data: dict):
    """
    각 엣지 AI(CCTV)의 API를 호출하여 작업을 지시함
    """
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
