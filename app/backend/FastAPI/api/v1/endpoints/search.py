from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, File, UploadFile, Form, BackgroundTasks, Header, Body, Request
from sqlmodel import Session, select
from typing import List, Optional, Dict
import os
import uuid
import anyio
import json
import shutil
import asyncio
from pathlib import Path

# [피드백 반영] 서버 자원 보호를 위한 동시 비디오 최적화 작업 제한 (CPU/IO 부하 방지)
# 세마포어를 사용하여 동시에 실행되는 ffmpeg 프로세스 수를 제한합니다.
MAX_CONCURRENT_OPTIMIZATION = 2
optimization_semaphore = asyncio.Semaphore(MAX_CONCURRENT_OPTIMIZATION)
# 진행 중인 작업을 추적하여 중복 실행 방지
active_optimizations = set()
import secrets
import httpx
from datetime import datetime, timedelta, timezone
from security import get_password_hash, verify_password, hash_token, verify_token_hash
import logging
import traceback

logger = logging.getLogger("uvicorn.error")

from database import get_session, engine
from models import SearchSession, AuditLog, User, Candidate, CandidateImage, CandidateClip, CCTV, RealtimeCandidate
from schemas import SearchSessionRead, SearchCreate, SearchStartRequest, SearchStartParams, AICallbackRequest, CandidateRead, CCTVRead, SearchCompleteRequest, SearchCompleteWrapper
from dependencies import get_current_user

import subprocess
from pathlib import Path

router = APIRouter()

# --- WebSocket 실시간 통신 관리 ---
class ConnectionManager:
    """
    프론트엔드 클라이언트와의 실시간 웹소켓 연결을 관리하는 클래스입니다.
    보안을 위해 search_id별로 연결을 관리하며, 해당 탐색 세션의 참가자에게만 데이터를 전송합니다.
    """
    def __init__(self):
        # search_id를 키로 하고, 해당 세션에 연결된 웹소켓 리스트를 값으로 가지는 딕셔너리
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, search_id: str):
        """새로운 웹소켓 연결을 수락하고 특정 search_id 그룹에 추가합니다."""
        await websocket.accept()
        if search_id not in self.active_connections:
            self.active_connections[search_id] = []
        self.active_connections[search_id].append(websocket)

    def disconnect(self, websocket: WebSocket, search_id: str):
        """연결이 끊긴 웹소켓을 해당 search_id 그룹에서 제거합니다."""
        if search_id in self.active_connections:
            self.active_connections[search_id].remove(websocket)
            # 해당 세션에 연결된 클라이언트가 없으면 키 삭제
            if not self.active_connections[search_id]:
                del self.active_connections[search_id]

    async def broadcast(self, message: dict, search_id: str):
        """
        특정 search_id에 연결된 모든 클라이언트에게 JSON 메시지를 전송합니다.
        다른 사용자의 탐색 결과가 유출되지 않도록 대상 세션을 검증합니다.
        """
        if search_id in self.active_connections:
            for connection in self.active_connections[search_id]:
                try: await connection.send_json(message)
                except: pass

manager = ConnectionManager()

@router.websocket("/ws/{search_id}")
async def websocket_endpoint(websocket: WebSocket, search_id: str):
    """
    웹소켓 엔드포인트: 프론트엔드 브라우저가 특정 search_id를 경로에 포함하여 접속합니다.
    (예: ws://localhost:8000/api/v1/search/ws/search-uuid-123)
    """
    await manager.connect(websocket, search_id)
    try:
        while True: 
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, search_id)

# --- 탐색 세션 관리 API ---

@router.get("/history")
async def get_search_history(db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """현재 사용자의 과거 탐색 이력 리스트를 조회합니다."""
    statement = select(SearchSession).where(SearchSession.user_id == current_user.id).order_by(SearchSession.created_at.desc())
    sessions = db.exec(statement).all()
    result = []
    for s in sessions:
        sd = s.dict() if hasattr(s, 'dict') else s.__dict__.copy()
        sd.pop('_sa_instance_state', None)
        sd["filters"] = {
            "start_time": s.search_start_time.isoformat() if s.search_start_time else None,
            "end_time": s.search_end_time.isoformat() if s.search_end_time else None,
            "cctv_ids": s.cctvs if s.cctvs else []
        }
        result.append(sd)
    return result

@router.post("/start", response_model=dict)
async def start_search(request: SearchStartRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """새로운 탐색을 시작하고 세션을 생성합니다."""
    try:
        start_time = datetime.fromisoformat(request.search_params.time_range.search_start_time.replace('Z', '+00:00'))
        end_time = datetime.fromisoformat(request.search_params.time_range.search_end_time.replace('Z', '+00:00'))
    except:
        start_time = end_time = datetime.now()

    auth_token = secrets.token_urlsafe(32)
    auth_token = secrets.token_urlsafe(32)
    # [보안 강화] 토큰은 해시화하여 저장 (AI 콜백 성능을 위해 SHA-256 사용)
    auth_token_hash = hash_token(auth_token)
    token_expires_at = datetime.now() + timedelta(hours=1)

    new_session = SearchSession(
        search_id=request.search_id,
        user_id=current_user.id,
        raw_text=request.search_params.raw_text,
        cctvs=request.search_params.cctv_ids,
        search_start_time=start_time,
        search_end_time=end_time,
        request_time=datetime.now(),
        auth_token_hash=auth_token_hash,
        token_expires_at=token_expires_at,
        extra_metadata=request.search_params.extra_metadata # [추가]
    )
    db.add(new_session)
    db.add(AuditLog(user_id=current_user.id, user_name=current_user.username, action_type="SEARCH_START", resource="SEARCH", resource_id=request.search_id, details=f"탐색 시작: {request.search_params.raw_text}"))
    db.commit()

    # Edge 장치들에게 탐색 작업 명령 전송 (비동기)
    background_tasks.add_task(notify_edge_devices, request.search_id, request.search_params, auth_token)

    # [테스트/시연용 데모 로직] 시연을 위해 가짜 데이터를 실시간처럼 쏴줍니다.
    # 운영(production) 환경에서는 보안 및 데이터 정합성을 위해 실행하지 않습니다.
    ENV = os.getenv("ENV", "development").lower()
    if ENV != "production":
        background_tasks.add_task(run_demo_search, request.search_id)

    return {"message": "Search started", "search_id": request.search_id, "auth_token": auth_token}

async def notify_edge_devices(search_id: str, params: SearchStartParams, auth_token: str):
    """
    선택된 각 CCTV(Edge) 장치에게 탐색 시작 명령을 전송합니다.
    """
    from database import engine
    from sqlmodel import Session as SQLSession
    with SQLSession(engine) as db:
        for cctv_id in params.cctv_ids:
            cctv = db.exec(select(CCTV).where(CCTV.cctv_id == cctv_id)).first()
            if not cctv or not cctv.cctv_url:
                print(f"[Edge Notification] CCTV {cctv_id} skip: URL 없음")
                continue
            
            try:
                # [Edge API 스펙] 각 엣지별로 해당 카메라 ID만 전송
                async with httpx.AsyncClient(timeout=5.0) as client:
                    await client.post(
                        f"{cctv.cctv_url}/search",
                        json={
                            "search_id": search_id,
                            "request_time": params.request_time, # 백엔드 요청 시각
                            "raw_text": params.raw_text,
                            "search_start_time": params.time_range.search_start_time,
                            "search_end_time": params.time_range.search_end_time,
                            "cctv_id": cctv_id, # 대상 엣지 자신의 ID만 전송
                            "extra_metadata": params.extra_metadata # [추가]
                        },
                        headers={"Authorization": f"Bearer {auth_token}"}
                    )
                    print(f"[Edge Notification] Success: {cctv_id}")
            except Exception as e:
                print(f"[Edge Notification] Error to {cctv_id}: {str(e)}")

async def run_demo_search(search_id: str):
    """
    [개발 모드 전용] 
    탐색 시작 후 몇 초 간격으로 데모 데이터(images/clips)를 전송하여
    실시간 수집 및 정렬 UI를 테스트할 수 있게 합니다.
    """
    # logger.info(f"[Demo] ENV Check: production에서도 시연을 위해 데모 데이터를 생성합니다.")

    logger.info(f"[Demo] Starting demo search for session: {search_id}")
    await asyncio.sleep(2) # 프론트엔드 로딩 및 WebSocket 연결 대기
    
    template_dir = os.path.join("storage", "candidates", "template")
    target_dir = os.path.join("storage", "candidates", search_id)
    
    try:
        os.makedirs(os.path.join(target_dir, "images"), exist_ok=True)
        os.makedirs(os.path.join(target_dir, "clips"), exist_ok=True)
    except Exception as e:
        logger.error(f"[Demo] Failed to create directories: {e}")
        return

    demo_items = [
        {"cam": "CAM-001", "uid": "CAM001_EVT20260208_001", "score": 0.81, "priority": 2, "ext": "png", "min": 5},
        {"cam": "CAM-001", "uid": "CAM001_EVT20260208_002", "score": 0.65, "priority": 2, "ext": "png", "min": 15},
        {"cam": "CAM-001", "uid": "CAM001_EVT20260208_003", "score": 0.42, "priority": 2, "ext": "png", "min": 25},
        {"cam": "CAM-002", "uid": "CAM002_EVT20260208_001", "score": 0.38, "priority": 2, "ext": "png", "min": 40},
        {"cam": "CAM-002", "uid": "CAM002_EVT20260208_002", "score": 0.35, "priority": 2, "ext": "png", "min": 55},
    ]

    try:
        with Session(engine) as db_sub:
            # 1. 세션 확인 (재시도 로직 포함)
            session = None
            for _ in range(5):
                session = db_sub.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
                if session: break
                logger.info(f"[Demo] Waiting for session {search_id} to be committed...")
                await asyncio.sleep(1)
            
            if not session:
                logger.error(f"[Demo] Search session {search_id} not found in DB after retries.")
                return

            # 2. CCTV 시딩
            for cam_id in ["CAM-001", "CAM-002"]:
                existing_cctv = db_sub.exec(select(CCTV).where(CCTV.cctv_id == cam_id)).first()
                if not existing_cctv:
                    logger.info(f"[Demo] Creating missing CCTV: {cam_id}")
                    # ID에서 마지막 숫자를 추출하여 좌표 생성 (CAM-001 -> 1)
                    try:
                        suffix_num = int(cam_id.split("-")[-1])
                    except:
                        suffix_num = 0

                    new_cctv = CCTV(
                        cctv_id=cam_id, 
                        label=f"테스트 카메라 ({cam_id})", 
                        x_pos=37.5 + (0.01 * suffix_num), 
                        y_pos=127.0 + (0.01 * suffix_num), # 기존 더미 좌표 유지
                        is_active=True
                    )
                    db_sub.add(new_cctv)
            db_sub.commit()

            # 3. 데이터 생성 및 전송 루프
            for item in demo_items:
                unique_uid = f"{search_id}_{item['uid']}"
                # [수정] 찍힌 날짜를 2월 8일 오후 3~4시 사이로 설정
                discovery_time = datetime(2026, 2, 8, 15, item['min'], 0)
                clip_start = discovery_time
                clip_end = discovery_time + timedelta(seconds=10)
                
                # 파일 복사 (I/O 차단 방지를 위해 비동기 스레드에서 실행)
                try:
                    await asyncio.to_thread(
                        shutil.copy2,
                        os.path.join(template_dir, "images", f"{item['uid']}.{item['ext']}"), 
                        os.path.join(target_dir, "images", f"{item['uid']}.{item['ext']}")
                    )
                    await asyncio.to_thread(
                        shutil.copy2,
                        os.path.join(template_dir, "clips", f"{item['uid']}.mp4"), 
                        os.path.join(target_dir, "clips", f"{item['uid']}.mp4")
                    )
                except Exception as e:
                    logger.warning(f"[Demo] File copy failed for {item['uid']}: {e}")

                cctv = db_sub.exec(select(CCTV).where(CCTV.cctv_id == item["cam"])).first()
                
                # 시연용 랜덤 벡터 생성 (유사도 검색 반영을 위함)
                import random
                dummy_vector = [random.uniform(-0.1, 0.1) for _ in range(512)]
                
                # 1. Candidate 생성 (모든 아이템은 과거 후보군이므로 Candidate 테이블에만 생성)
                entry_candidate = Candidate(
                    event_uid=unique_uid, 
                    search_session_id=session.id, 
                    cctv_db_id=cctv.id if cctv else None, 
                    cctv_id=item["cam"], 
                    siglip_score=item["score"], 
                    edge_score=0.85, 
                    embedding=dummy_vector,
                    created_at=discovery_time
                )
                db_sub.add(entry_candidate)
                db_sub.flush()
                db_sub.refresh(entry_candidate)

                img_web = f"/storage/candidates/{search_id}/images/{item['uid']}.{item['ext']}"
                vid_web = f"/storage/candidates/{search_id}/clips/{item['uid']}.mp4"
                
                img = CandidateImage(
                    candidate_id=entry_candidate.id, 
                    realtime_candidate_id=None, 
                    web_image_path=img_web
                )
                db_sub.add(img)
                db_sub.flush()
                db_sub.refresh(img)

                clip = CandidateClip(
                    candidate_id=entry_candidate.id, 
                    realtime_candidate_id=None, 
                    web_clip_path=vid_web, 
                    thumbnail_image_id=img.id, 
                    clip_start_time=clip_start, 
                    clip_end_time=clip_end, 
                    duration_sec=10.0, 
                    priority=item["priority"]
                )
                db_sub.add(clip)
                db_sub.commit() # 각 아이템별로 확정

                # 웹소켓 브로드캐스트
                await manager.broadcast({
                    "type": "new_candidate", "priority": item["priority"], "search_id": search_id, 
                    "candidate": {
                        "id": unique_uid, 
                        "dbId": entry_candidate.id, 
                        "cameraId": item["cam"], 
                        "cameraName": getattr(cctv, 'label', item["cam"]), 
                        "seen_at": clip_start.isoformat(),
                        "clip_start_time": clip_start.isoformat(),
                        "clip_end_time": clip_end.isoformat(),
                        "similarity": item["score"] if item["priority"] == 2 else 0, 
                        "thumbnailUrl": img_web, 
                        "videoUrl": vid_web, 
                        "duration": 10.0
                    }
                }, search_id=search_id)
                logger.info(f"[Demo] Broadcast new_candidate: {unique_uid}")
                await asyncio.sleep(1.5)

        # 탐색 종료 신호
        await manager.broadcast({
            "type": "search_complete", 
            "search_id": search_id
        }, search_id=search_id)
        logger.info(f"[Demo] Search session {search_id} completed.")

    except Exception as e:
        logger.error(f"[Demo] Error: {e}")
        logger.error(traceback.format_exc())

@router.post("/stop", response_model=dict)
async def stop_search(request: dict, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """현재 진행 중인 탐색을 중단합니다."""
    search_id = request.get("search_id")
    session = db.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")
    
    # status 필드가 제거되었으므로, 중단 로그만 기록하거나 필요한 경우 다른 방식으로 플래그 관리
    db.add(AuditLog(user_id=current_user.id, user_name=current_user.username, action_type="SEARCH_STOP", resource="SEARCH", resource_id=search_id, details=f"탐색 중단: {session.raw_text}"))
    db.commit()

# --- 헬퍼 함수: 비디오 최적화 ---
async def optimize_video_for_web(input_path: str):
    """
    비동기 subprocess를 사용하여 영상을 H.264로 변환하고 웹 최적화(faststart)를 수행합니다.
    [피드백 반영] 세마포어를 사용하여 동시 실행 수를 제한하고 자원 고갈을 방지합니다.
    """
    if input_path in active_optimizations:
        logger.info(f"[Optimize] Task already in progress for: {input_path}")
        return False
    
    active_optimizations.add(input_path)
    
    async with optimization_semaphore:
        input_path_obj = Path(input_path)
        output_path = input_path_obj.with_name(f"{input_path_obj.stem}_temp.mp4")
        
        try:
            # [보안 및 안정성 강화] ffmpeg 실행 파일의 절대 경로를 조회하여 사용합니다.
            ffmpeg_path = shutil.which("ffmpeg") or "ffmpeg"
            command = [
                ffmpeg_path, "-y", "-i", str(input_path),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-movflags", "+faststart", # 브라우저에서 버퍼링 없이 즉시 재생 가능하게 함
                "-c:a", "aac",
                str(output_path)
            ]
            
            logger.info(f"[Optimize] Starting (Concurrent limit active): {' '.join(command)}")
            
            # 비동기 프로세스 실행 (FastAPI 이벤트 루프 차단 방지)
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                # 변환 성공 시에만 교체 (데이터 유실 방지)
                if output_path.exists():
                    os.replace(output_path, input_path)
                    logger.info(f"[Optimize] Success: {input_path}")
                    return True
            else:
                logger.error(f"[Optimize] FFmpeg failed ({process.returncode}): {stderr.decode()}")
                return False
        except Exception as e:
            logger.error(f"[Optimize] Exception: {str(e)}")
            if output_path.exists():
                os.remove(output_path)
            return False
        finally:
            # 작업 완료 후(성공/실패 무관) 추적 목록에서 제거
            active_optimizations.discard(input_path)

# --- AI 결과 수신 (콜백) ---

@router.post("/callback/complete", response_model=dict)
# @router.post("/callback/complete/{test_token}", response_model=dict)
async def search_complete_callback(
    request: Request,
    authorization: str = Header(None), 
    test_token: Optional[str] = None, 
    db: Session = Depends(get_session)
):
    """
    메인 AI가 분석 종료를 알리는 콜백입니다. 
    가장 유연한 처리를 위해 본문을 직접 파싱합니다.
    """
    try:
        body = await request.json()
    except:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    # data 래퍼가 있는 경우와 없는 경우 모두 대응
    data = body.get("data", body)
    search_id = data.get("search_id")
    cctv_id = data.get("cctv_id")

    if not search_id or not cctv_id:
        logger.error(f"[Complete Callback] Payload missing fields: {body}")
        raise HTTPException(status_code=422, detail="search_id and cctv_id are required")

    # 1. 인증 확인
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
    elif test_token:
        token = test_token

    ENV = os.getenv("ENV", "development").lower()
    DEV_BYPASS_TOKEN = "mia-debug-token-2026"

    if not token:
        if ENV == "development":
            token = DEV_BYPASS_TOKEN
        else:
            raise HTTPException(status_code=401, detail="Missing Authorization header")

    session = db.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
    if not session: 
        logger.error(f"[Complete Callback] Session not found: {search_id}")
        raise HTTPException(status_code=404, detail="세션 없음")
    
    # [보안 강화] 해시 검증
    if not (ENV == "development" and token == DEV_BYPASS_TOKEN):
        if not verify_token_hash(token, session.auth_token_hash):
            raise HTTPException(status_code=403, detail="잘못된 인증 토큰입니다.")
        
        # [수정] naive datetime 비교 시 발생할 수 있는 TypeError 방지
        current_now = datetime.now(timezone.utc)
        expires_at = session.token_expires_at
        if expires_at and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
            
        if expires_at and current_now > expires_at:
            raise HTTPException(status_code=403, detail="인증 토큰이 만료되었습니다. (TTL 초과)")

    # [CCTV별 종료 상태 관리 - 레이스 컨디션 해결] 
    # [피드백 반영] 여러 엣지에서 동시 콜백 시 데이터 유실을 막기 위해 
    # 리스트를 메모리로 읽지 않고 DB 레벨에서 원자적(Atomic)으로 업데이트합니다.
    from sqlalchemy import text
    db.execute(
        text("""
            UPDATE search_sessions 
            SET completed_cctvs = CASE 
                WHEN completed_cctvs IS NULL THEN jsonb_build_array(:cctv_id)
                WHEN NOT (completed_cctvs @> jsonb_build_array(:cctv_id)) THEN completed_cctvs || jsonb_build_array(:cctv_id)
                ELSE completed_cctvs
            END
            WHERE search_id = :search_id
        """),
        {"cctv_id": cctv_id, "search_id": search_id}
    )
    db.commit()
    db.refresh(session)
    completed_list = session.completed_cctvs or []

    # 2. 모든 CCTV가 탐색을 마쳤는지 확인
    # 처음 탐색을 시작할 때 지정한 CCTV 목록(target_cctvs)과 현재까지 완료 신호를 보낸 목록을 비교합니다.
    target_cctvs = set(session.cctvs) if session.cctvs else set()
    completed_set = set(completed_list)

    # 모든 대상 CCTV가 완료 신호를 보냈다면 프론트엔드에 최종 종료 신호 전송
    if target_cctvs and target_cctvs.issubset(completed_set):
        await manager.broadcast({
            "type": "search_complete", 
            "search_id": search_id
        }, search_id=search_id)
        return {
            "message": "All CCTVs completed", 
            "search_id": search_id
        }
    
    return {
        "message": f"CCTV {cctv_id} completed", 
        "search_id": search_id,
        "progress": f"{len(completed_set)}/{len(target_cctvs)}"
    }

@router.post("/callback", response_model=dict)
# @router.post("/callback/{test_token}", response_model=dict)
async def ai_callback(
    data: str = Form(...), 
    thumbnail_image: Optional[UploadFile] = File(None), 
    clip_video: Optional[UploadFile] = File(None), 
    authorization: str = Header(None),
    test_token: Optional[str] = None,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_session)
):
    """ Main AI로부터 정제/검증된 분석 결과를 수신하는 콜백 엔드포인트입니다. """
    # 1. 인증 토큰 추출 (Header 우선, 없으면 Path parameter 확인)
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
    elif test_token:
        token = test_token

    # [개발 편의] 개발 모드에서 토큰이 전혀 없는 경우를 대비한 처리
    ENV = os.getenv("ENV", "development").lower()
    DEV_BYPASS_TOKEN = "mia-debug-token-2026"
    
    if not token:
        if ENV == "development":
            token = DEV_BYPASS_TOKEN # 개발 환경에서는 기본 테스트 키 사용 허용
        else:
            raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")

    # 2. 결과 파싱
    try: cb = AICallbackRequest.parse_raw(data)
    except Exception as e: raise HTTPException(status_code=400, detail=str(e))
    
    # 3. 세션 및 토큰 검증
    session = db.exec(select(SearchSession).where(SearchSession.search_id == cb.search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")
    
     # [보안 강화] 해시 검증 (성능을 위해 SHA-256 사용)
    # 개발 환경에서 고정 테스트 키(DEV_BYPASS_TOKEN)를 사용하는 경우 검증 통과
    if not (ENV == "development" and token == DEV_BYPASS_TOKEN):
        if not verify_token_hash(token, session.auth_token_hash):
            raise HTTPException(status_code=403, detail="잘못된 인증 토큰입니다.")
            
        # [수정] naive datetime 비교 시 발생할 수 있는 TypeError 방지
        current_now = datetime.now(timezone.utc)
        expires_at = session.token_expires_at
        if expires_at and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at and current_now > expires_at:
            raise HTTPException(status_code=403, detail="인증 토큰이 만료되었습니다. (TTL 초과)")

    # [피드백 반영] 문자열 cctv_id를 통해 실제 DB의 CCTV 객체(PK) 조회
    cctv_record = db.exec(select(CCTV).where(CCTV.cctv_id == cb.cctv_id)).first()
    cctv_db_id = cctv_record.id if cctv_record else None

    # [저장 경로 설정] Pathlib을 사용하여 경로 지정을 더 직관적이고 견고하게 수정
    from pathlib import Path
    current_path = Path(__file__).resolve()
    # endpoints < v1 < api < FastAPI (총 4단계 위로 이동)
    fastapi_root = current_path.parents[3] 
    base_dir = fastapi_root / "storage" / "candidates" / cb.search_id
    
    os.makedirs(base_dir / "images", exist_ok=True)
    os.makedirs(base_dir / "clips", exist_ok=True)

    img_web = f"/storage/candidates/{cb.search_id}/images/{cb.event_uid}.jpg"
    vid_web = f"/storage/candidates/{cb.search_id}/clips/{cb.event_uid}.mp4"

    if thumbnail_image:
        file_path = os.path.join(base_dir, "images", f"{cb.event_uid}.jpg")
        async with await anyio.open_file(file_path, "wb") as f:
            await f.write(await thumbnail_image.read())
        logger.info(f"[Callback] Thumbnail saved: {file_path}")
    else:
        logger.warning(f"[Callback] No thumbnail_image received for {cb.event_uid}")

    if clip_video:
        file_path = os.path.join(base_dir, "clips", f"{cb.event_uid}.mp4")
        async with await anyio.open_file(file_path, "wb") as f:
            await f.write(await clip_video.read())
        logger.info(f"[Callback] Clip saved: {file_path}")
        
        # [추가] 브라우저 재생 호환성 및 스트리밍 성능을 위해 백그라운드에서 최적화 수행
        background_tasks.add_task(optimize_video_for_web, file_path)
    else:
        logger.warning(f"[Callback] No clip_video received for {cb.event_uid}")

    discovery_time = cb.clip_start_time or datetime.now()
    if cb.priority == 1:
        entry = RealtimeCandidate(
            event_uid=cb.event_uid, 
            search_session_id=session.id, 
            cctv_db_id=cctv_db_id, 
            cctv_id=cb.cctv_id, # [추가] 비즈니스 ID 저장
            edge_score=cb.edge_score, # [추가] 엣지 점수 저장
            created_at=discovery_time,
            extra_metadata=cb.metadata # [추가]
        )
    else:
        entry = Candidate(
            event_uid=cb.event_uid, 
            search_session_id=session.id, 
            cctv_db_id=cctv_db_id, 
            cctv_id=cb.cctv_id, # [추가] 비즈니스 ID 저장
            siglip_score=cb.siglip_score, 
            edge_score=cb.edge_score, # [추가] 엣지 점수 저장
            embedding=cb.embedding,     # [추가] 벡터값 저장
            created_at=discovery_time,
            extra_metadata=cb.metadata # [추가]
        )
    
    db.add(entry); db.flush(); db.refresh(entry)

    img = CandidateImage(candidate_id=entry.id if cb.priority == 2 else None, realtime_candidate_id=entry.id if cb.priority == 1 else None, web_image_path=img_web)
    db.add(img); db.flush(); db.refresh(img)

    st = cb.clip_start_time or (discovery_time - timedelta(seconds=5))
    et = cb.clip_end_time or (discovery_time + timedelta(seconds=5))
    dur = cb.duration_sec or (et - st).total_seconds()

    clip = CandidateClip(candidate_id=entry.id if cb.priority == 2 else None, realtime_candidate_id=entry.id if cb.priority == 1 else None, web_clip_path=vid_web, thumbnail_image_id=img.id, clip_start_time=st, clip_end_time=et, duration_sec=dur, priority=cb.priority)
    db.add(clip); db.commit()

    # [실시간 알림 전송] 
    # 특정 search_id 그룹에 있는 참가자들에게만 실시간 발견 정보를 브로드캐스트합니다.
    await manager.broadcast({
        "type": "new_candidate",
        "priority": cb.priority, 
        "search_id": cb.search_id, 
        "candidate": {
            "id": cb.event_uid, 
            "dbId": entry.id, 
            "cameraId": cb.cctv_id, 
            "cameraName": cctv_record.label if cctv_record else cb.cctv_id,
            "seen_at": discovery_time.isoformat(), 
            "similarity": cb.siglip_score, 
            "thumbnailUrl": img_web, 
            "videoUrl": vid_web, 
            "duration": dur
        }
    }, search_id=cb.search_id) # 대상 세션 지정
    return {"message": "Recorded", "id": entry.id}



# --- 결과 조회 API ---

@router.get("/{search_id}/candidates", response_model=List[CandidateRead])
async def list_candidates(search_id: str, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """특정 탐색 세션에서 발견된 과거 후보군들 리스트를 조회합니다. (/api/v1/search/{search_id}/candidates)"""
    session = db.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")
    
    from sqlalchemy.orm import selectinload, joinedload
    # [피드백 반영] CCTV 정보를 함께 로드하여 스키마 벨리데이터에서 문자열 ID를 추출할 수 있게 함
    candidates = db.exec(
        select(Candidate)
        .where(Candidate.search_session_id == session.id)
        .options(
            selectinload(Candidate.images), 
            selectinload(Candidate.clips),
            joinedload(Candidate.cctv)
        )
        .order_by(Candidate.siglip_score.desc())
    ).unique().all()
    return candidates

@router.get("/candidates/similarity/{candidate_id}", response_model=List[CandidateRead])
async def get_similar_candidates(candidate_id: int, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """
    [백엔드 벡터 검색] 특정 후보군과 유사한 객체들의 동선을 조회합니다.
    - PostgreSQL + pgvector를 사용하여 백엔드에서 직접 유사도 검색을 수행합니다.
    - 코사인 유사도(cosine distance) 기반으로 가장 유사한 10개의 후보를 반환합니다.
    - 벡터 데이터가 없는 경우 siglip_score 기준으로 폴백합니다.
    """
    try:
        import httpx
        ENV = os.getenv("ENV", "development").lower()
        MAIN_AI_URL = os.getenv("MAIN_AI_URL", "http://localhost:5000")
        
        print(f"[Similarity Search] Start for ID: {candidate_id}, ENV: {ENV}")

        # 1. 기준 후보군 확인 (과거 또는 실시간 테이블에서 검색)
        candidate = db.get(Candidate, candidate_id)
        if not candidate:
            candidate = db.get(RealtimeCandidate, candidate_id)
            
        if not candidate:
            print(f"[Similarity Search] Candidate {candidate_id} not found.")
            raise HTTPException(status_code=404, detail="기준 후보군을 찾을 수 없습니다. (ID: {})".format(candidate_id))

        print(f"[Similarity Search] Found candidate: {candidate.event_uid}, Session: {candidate.search_session_id}")

        # 2. 벡터 검색 로직: 백엔드 DB(PostgreSQL + pgvector)를 활용한 자체 유사도 검색
        # [수정] 이제 더미 데이터에도 벡터가 들어가므로, ENV에 상관없이 벡터만 있으면 실제 검색 엔진을 수행합니다.
        embedding = getattr(candidate, "embedding", None)
        
        if embedding is not None:
            print(f"[Similarity Search] Using Vector Search for {candidate_id}")
            try:
                from sqlalchemy.orm import selectinload, joinedload
                
                # pgvector의 cosine distance (<=>) 연산자를 사용하여 유사한 순서로 조회
                # - <-> : L2 Distance (Euclidean)
                # - <=> : Cosine Distance (방향 유사도)
                # 거리가 작을수록 유사도가 높음
                statement = (
                    select(Candidate)
                    .where(Candidate.search_session_id == candidate.search_session_id)
                    .where(Candidate.id != candidate_id) # 자기 자신 제외
                    .options(
                        selectinload(Candidate.images), 
                        selectinload(Candidate.clips),
                        joinedload(Candidate.cctv)
                    )
                    .order_by(Candidate.embedding.cosine_distance(embedding))
                    .limit(10)
                )
                
                similar_items = db.exec(statement).unique().all()
                print(f"[Similarity Search] Vector results count: {len(similar_items)}")
                return similar_items

            except Exception as e:
                logger.error(f"[Similarity Search] Vector Search System Error: {str(e)}", exc_info=True)
                
                # 운영 환경에서는 치명적 오류 시 Fallback 하지 않고 에러 반환 (추적 용이성)
                if ENV == "production":
                    raise HTTPException(
                        status_code=500, 
                        detail="벡터 검색 엔진 오류가 발생했습니다. 시스템 관리자에게 문의하세요."
                    )
                # 개발 환경에서는 점수 기반으로 폴백 허용
                print(f"[Similarity Search] Warning: Vector search failed, falling back to Score Search. Error: {e}")

        # 3. 개발 환경 또는 벡터 데이터가 없는 경우: 기본 AI 점수(siglip_score) 순으로 반환
        print(f"[Similarity Search] Falling back to Score Search for {candidate_id}")
        from sqlalchemy.orm import selectinload, joinedload
        similar_items = db.exec(
            select(Candidate)
            .where(Candidate.search_session_id == candidate.search_session_id)
            .where(Candidate.id != candidate_id) # 자기 자신 제외
            .options(
                selectinload(Candidate.images), 
                selectinload(Candidate.clips),
                joinedload(Candidate.cctv)
            )
            .order_by(Candidate.siglip_score.desc())
            .limit(10)
        ).unique().all()
        print(f"[Similarity Search] Score results count: {len(similar_items)}")
        return similar_items

    except Exception as e:
        print(f"[Similarity Search] CRITICAL ERROR: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"백엔드 유사도 검색 중 치명적 오류 발생: {str(e)}")
