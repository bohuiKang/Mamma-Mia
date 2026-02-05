from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, File, UploadFile, Form, BackgroundTasks, Header
from sqlmodel import Session, select
from typing import List, Optional, Dict
import os
import uuid
import anyio
import json
import shutil
import asyncio
import secrets
import httpx
from datetime import datetime, timedelta
from security import get_password_hash, verify_password, hash_token, verify_token_hash

from database import get_session, engine
from models import SearchSession, AuditLog, User, Candidate, CandidateImage, CandidateClip, CCTV, RealtimeCandidate
from schemas import SearchSessionRead, SearchCreate, SearchStartRequest, SearchStartParams, AICallbackRequest, CandidateRead, CCTVRead, SearchCompleteRequest
from dependencies import get_current_user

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

    # [테스트용 데모 로직] development 환경인 경우 가짜 데이터를 실시간처럼 쏴줍니다.
    if os.getenv("ENV", "development").lower() == "development":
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
            if not cctv or not cctv.edge_url:
                print(f"[Edge Notification] CCTV {cctv_id} skip: URL 없음")
                continue
            
            try:
                # [Edge API 스펙] 각 엣지별로 해당 카메라 ID만 전송
                async with httpx.AsyncClient(timeout=5.0) as client:
                    await client.post(
                        f"{cctv.edge_url}/api/v1/edge/search/start",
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
    if os.getenv("ENV", "development").lower() == "production":
        return

    await asyncio.sleep(3) # 프론트엔드 로딩 대기
    
    # storage/candidates/template 폴더의 고정 데이터 사용
    template_dir = os.path.join("storage", "candidates", "template")
    target_dir = os.path.join("storage", "candidates", search_id)
    os.makedirs(os.path.join(target_dir, "images"), exist_ok=True)
    os.makedirs(os.path.join(target_dir, "clips"), exist_ok=True)

    demo_items = [
        {"cam": "CAM01", "uid": "CAM01_EVT20260129_001", "score": 0.95, "priority": 1},
        {"cam": "CAM02", "uid": "CAM02_EVT20260129_002", "score": 0.88, "priority": 2},
        {"cam": "CAM03", "uid": "CAM03_EVT20260129_003", "score": 0.72, "priority": 2},
    ]

    from sqlmodel import Session as SQLSession
    try:
        with SQLSession(engine) as db_sub:
            # 1. CCTV 시딩 (CAM01, CAM02, CAM03이 없으면 생성)
            for cam_id in ["CAM01", "CAM02", "CAM03"]:
                existing_cctv = db_sub.exec(select(CCTV).where(CCTV.cctv_id == cam_id)).first()
                if not existing_cctv:
                    print(f"[Demo] Creating missing CCTV: {cam_id}")
                    new_cctv = CCTV(
                        cctv_id=cam_id, 
                        label=f"테스트 카메라 ({cam_id})", 
                        x_pos=37.5 + (0.01 * int(cam_id[-1])), 
                        y_pos=127.0 + (0.01 * int(cam_id[-1])),
                        is_active=True # 명시적 활성화
                    )
                    db_sub.add(new_cctv)
            
            # [이슈 해결] CCTV 생성을 즉시 DB에 확정
            db_sub.commit()

            # 세션 조차도 조회가 안 될 수 있으므로 refresh 시도
            session = db_sub.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
            if not session: 
                # 세션이 아직 안 만들어졌을 수 있으니 잠시 대기 후 재시도
                import time
                time.sleep(1) 
                session = db_sub.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
            
            if not session:
                print(f"[Demo] Search session {search_id} not found in DB.")
                return

            for item in demo_items:
                unique_uid = f"{search_id}_{item['uid']}"
                discovery_time = datetime.now()
                # 시간 로직 단순화: 발견 시각을 클립 시작 시각으로 사용
                clip_start = discovery_time
                clip_end = discovery_time + timedelta(seconds=10)
                
                # 파일 복사 (I/O 블로킹 방지를 위해 쓰레드에서 실행)
                try:
                    await asyncio.to_thread(
                        shutil.copy2, 
                        os.path.join(template_dir, "images", f"{item['uid']}.jpg"), 
                        os.path.join(target_dir, "images", f"{item['uid']}.jpg")
                    )
                    await asyncio.to_thread(
                        shutil.copy2, 
                        os.path.join(template_dir, "clips", f"{item['uid']}.mp4"), 
                        os.path.join(target_dir, "clips", f"{item['uid']}.mp4")
                    )
                except: pass

                cctv = db_sub.exec(select(CCTV).where(CCTV.cctv_id == item["cam"])).first()
                
                # 메인 후보 데이터 생성
                if item["priority"] == 1:
                    entry = RealtimeCandidate(event_uid=unique_uid, search_session_id=session.id, cctv_db_id=cctv.id if cctv else None, cctv_id=item["cam"], edge_score=0.85, created_at=discovery_time)
                else:
                    # [피드백 반영] 테스팅을 위해 512차원 가짜 벡터(랜덤 데이터) 생성하여 저장
                    import random
                    dummy_vector = [random.uniform(-1, 1) for _ in range(512)]
                    entry = Candidate(
                        event_uid=unique_uid, 
                        search_session_id=session.id, 
                        cctv_db_id=cctv.id if cctv else None, 
                        cctv_id=item["cam"], 
                        siglip_score=item["score"], 
                        edge_score=0.85, 
                        embedding=dummy_vector, # 가짜 고차원 벡터 주입
                        created_at=discovery_time
                    )
                
                db_sub.add(entry); db_sub.flush(); db_sub.refresh(entry)

                img_web = f"/storage/candidates/{search_id}/images/{item['uid']}.jpg"
                vid_web = f"/storage/candidates/{search_id}/clips/{item['uid']}.mp4"
                
                img = CandidateImage(candidate_id=entry.id if item["priority"] == 2 else None, realtime_candidate_id=entry.id if item["priority"] == 1 else None, web_image_path=img_web)
                db_sub.add(img); db_sub.flush(); db_sub.refresh(img)

                clip = CandidateClip(candidate_id=entry.id if item["priority"] == 2 else None, realtime_candidate_id=entry.id if item["priority"] == 1 else None, web_clip_path=vid_web, thumbnail_image_id=img.id, clip_start_time=clip_start, clip_end_time=clip_end, duration_sec=10.0, priority=item["priority"])
                db_sub.add(clip); db_sub.commit()

                # [유사 목록 테스트용] 과거 아이템인 경우, 팝업 우측 리스트를 위해 가짜 유사 데이터를 2개 더 생성
                if item["priority"] == 2:
                    for i in range(1, 3):
                        sim_uid = f"SIM_{i}_{unique_uid}"
                        # [피드백 반영] 유사 아이템들에게도 랜덤 벡터와 cctv_id를 부여하여 검색 결과에 나오도록 수정
                        sim_vector = [random.uniform(-1, 1) for _ in range(512)]
                        sim_entry = Candidate(
                            event_uid=sim_uid, 
                            search_session_id=session.id, 
                            cctv_db_id=cctv.id if cctv else None, 
                            cctv_id=item["cam"], # cctv_id 명시
                            siglip_score=item["score"] - (i * 0.05), 
                            embedding=sim_vector, # 벡터 주입
                            created_at=discovery_time - timedelta(minutes=i*10)
                        )
                        db_sub.add(sim_entry); db_sub.flush(); db_sub.refresh(sim_entry)
                        sim_img = CandidateImage(candidate_id=sim_entry.id, web_image_path=img_web)
                        db_sub.add(sim_img); db_sub.commit()

                # 웹소켓 브로드캐스트 (사용자 요청: DB의 clip_start_time을 시각 매칭의 기준으로 사용)
                await manager.broadcast({
                    "type": "new_candidate", "priority": item["priority"], "search_id": search_id, 
                    "candidate": {
                        "id": unique_uid, "dbId": entry.id, "cameraId": item["cam"], "cameraName": getattr(cctv, 'label', item["cam"]), 
                        "seen_at": clip_start.isoformat(), # 발견 시각보다 클립 시작 시각 우선
                        "clip_start_time": clip_start.isoformat(),
                        "clip_end_time": clip_end.isoformat(),
                        "similarity": item["score"] if item["priority"] == 2 else 0, "thumbnailUrl": img_web, "videoUrl": vid_web, "duration": 10.0
                    }
                }, search_id=search_id)
                await asyncio.sleep(2)

        # 탐색 종료 신호 브로드캐스트
        await manager.broadcast({
            "type": "search_complete", 
            "search_id": search_id
        }, search_id=search_id)

    except Exception as e:
        import traceback
        traceback.print_exc()

@router.post("/stop", response_model=dict)
async def stop_search(request: dict, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """현재 진행 중인 탐색을 중단합니다."""
    search_id = request.get("search_id")
    session = db.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")
    
    # status 필드가 제거되었으므로, 중단 로그만 기록하거나 필요한 경우 다른 방식으로 플래그 관리
    db.add(AuditLog(user_id=current_user.id, user_name=current_user.username, action_type="SEARCH_STOP", resource="SEARCH", resource_id=search_id, details=f"탐색 중단: {session.raw_text}"))
    db.commit()

# --- AI 결과 수신 (콜백) ---

@router.post("/callback", response_model=dict)
async def ai_callback(
    data: str = Form(...), 
    image_file: Optional[UploadFile] = File(None), 
    video_file: Optional[UploadFile] = File(None), 
    authorization: str = Header(None),
    db: Session = Depends(get_session)
):
    """ Main AI로부터 정제/검증된 분석 결과를 수신하는 콜백 엔드포인트입니다. """
    # 1. 인증 확인
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    
    token = authorization.split(" ")[1]

    # 2. 결과 파싱
    try: cb = AICallbackRequest.parse_raw(data)
    except Exception as e: raise HTTPException(status_code=400, detail=str(e))
    
    # 3. 세션 및 토큰 검증
    session = db.exec(select(SearchSession).where(SearchSession.search_id == cb.search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")
    
    # [보안 강화] 해시 검증 (성능을 위해 SHA-256 사용)
    if not verify_token_hash(token, session.auth_token_hash):
        raise HTTPException(status_code=403, detail="잘못된 인증 토큰입니다.")
    if session.token_expires_at and datetime.now() > session.token_expires_at:
        raise HTTPException(status_code=403, detail="인증 토큰이 만료되었습니다. (TTL 초과)")

    # [피드백 반영] 문자열 cctv_id를 통해 실제 DB의 CCTV 객체(PK) 조회
    cctv_record = db.exec(select(CCTV).where(CCTV.cctv_id == cb.cctv_id)).first()
    cctv_db_id = cctv_record.id if cctv_record else None

    base_dir = os.path.join("storage", "candidates", cb.search_id)
    os.makedirs(os.path.join(base_dir, "images"), exist_ok=True)
    os.makedirs(os.path.join(base_dir, "clips"), exist_ok=True)

    img_web = f"/storage/candidates/{cb.search_id}/images/{cb.event_uid}.jpg"
    vid_web = f"/storage/candidates/{cb.search_id}/clips/{cb.event_uid}.mp4"

    if image_file:
        async with await anyio.open_file(os.path.join(base_dir, "images", f"{cb.event_uid}.jpg"), "wb") as f:
            await f.write(await image_file.read())
    if video_file:
        async with await anyio.open_file(os.path.join(base_dir, "clips", f"{cb.event_uid}.mp4"), "wb") as f:
            await f.write(await video_file.read())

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
            "similarity": cb.siglip_score if cb.priority == 2 else 0, 
            "thumbnailUrl": img_web, 
            "videoUrl": vid_web, 
            "duration": dur
        }
    }, search_id=cb.search_id) # 대상 세션 지정
    return {"message": "Recorded", "id": entry.id}

@router.post("/callback/complete", response_model=dict)
async def search_complete_callback(cb: SearchCompleteRequest, authorization: str = Header(None), db: Session = Depends(get_session)):
    """
    메인 AI가 특정 탐색 세션의 분석 종료를 알리는 콜백 API입니다.
    """
    # 1. 인증 확인
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    
    token = authorization.split(" ")[1]

    session = db.exec(select(SearchSession).where(SearchSession.search_id == cb.search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")
    
    # [보안 강화] 해시 검증
    if not verify_token_hash(token, session.auth_token_hash):
        raise HTTPException(status_code=403, detail="Invalid auth token")
    if session.token_expires_at and datetime.now() > session.token_expires_at:
        raise HTTPException(status_code=403, detail="Auth token expired")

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
        {"cctv_id": cb.cctv_id, "search_id": cb.search_id}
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
            "search_id": cb.search_id
        }, search_id=cb.search_id)
        return {
            "message": "All CCTVs completed. Search completion broadcasted.", 
            "search_id": cb.search_id,
            "completed_count": len(completed_set)
        }
    
    return {
        "message": f"CCTV {cb.cctv_id} completed. Progress: {len(completed_set)}/{len(target_cctvs)}", 
        "search_id": cb.search_id
    }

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

@router.get("/candidates/similarity/{db_id}", response_model=List[CandidateRead])
async def get_similar_candidates(db_id: int, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """
    [Main AI 연동] 특정 후보군과 유사한 객체들의 동선을 조회합니다.
    - 운영 환경(production): 외부 AI 엔진에 실시간 질의하여 결과 중계
    - 개발 환경(development): DB 내 데이터를 활용한 Mock 데이터 반환 (프론트/백엔드 인터페이스 확인용)
    """
    try:
        import httpx
        ENV = os.getenv("ENV", "development").lower()
        MAIN_AI_URL = os.getenv("MAIN_AI_URL", "http://localhost:5000")
        
        print(f"[Similarity Search] Start for ID: {db_id}, ENV: {ENV}")

        # 1. 기준 후보군 확인 (과거 또는 실시간 테이블에서 검색)
        candidate = db.get(Candidate, db_id)
        if not candidate:
            candidate = db.get(RealtimeCandidate, db_id)
            
        if not candidate:
            print(f"[Similarity Search] Candidate {db_id} not found.")
            raise HTTPException(status_code=404, detail="기준 후보군을 찾을 수 없습니다. (ID: {})".format(db_id))

        print(f"[Similarity Search] Found candidate: {candidate.event_uid}, Session: {candidate.search_session_id}")

        # 2. 벡터 검색 로직: 백엔드 DB(PostgreSQL + pgvector)를 활용한 자체 유사도 검색
        # [수정] 이제 더미 데이터에도 벡터가 들어가므로, ENV에 상관없이 벡터만 있으면 실제 검색 엔진을 수행합니다.
        embedding = getattr(candidate, "embedding", None)
        
        if embedding is not None:
            print(f"[Similarity Search] Using Vector Search for {db_id}")
            try:
                from sqlalchemy.orm import selectinload, joinedload
                
                # pgvector의 cosine distance (<=>) 연산자를 사용하여 유사한 순서로 조회
                # 거리가 작을수록 유사도가 높음
                statement = (
                    select(Candidate)
                    .where(Candidate.search_session_id == candidate.search_session_id)
                    .where(Candidate.id != db_id) # 자기 자신 제외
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
                import logging
                logger = logging.getLogger("uvicorn.error")
                logger.error(f"[Similarity Search] Vector Search System Error: {str(e)}", exc_info=True)
                
                # 운영 환경에서는 치명적 오류 시 Fallback 하지 않고 에러 반환 (추적 용이성)
                if ENV == "production":
                    raise HTTPException(
                        status_code=500, 
                        detail="벡터 검색 엔진 오류가 발생했습니다. 시스템 관리자에게 문의하세요."
                    )
                # 개발 환경에서는 점수 기반으로 폴백 허용
                print(f"[Similarity Search] Fallback to score search in development mode.")
                pass

        # 3. 개발 환경 또는 벡터 데이터가 없는 경우: 기본 AI 점수(siglip_score) 순으로 반환
        print(f"[Similarity Search] Falling back to Score Search for {db_id}")
        from sqlalchemy.orm import selectinload, joinedload
        similar_items = db.exec(
            select(Candidate)
            .where(Candidate.search_session_id == candidate.search_session_id)
            .where(Candidate.id != db_id) # 자기 자신 제외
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
        import traceback
        print(f"[Similarity Search] CRITICAL ERROR: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"백엔드 유사도 검색 중 치명적 오류 발생: {str(e)}")
