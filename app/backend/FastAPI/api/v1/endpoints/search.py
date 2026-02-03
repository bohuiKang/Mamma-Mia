from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, File, UploadFile, Form, BackgroundTasks
from sqlmodel import Session, select
from typing import List, Optional, Dict
import os
import uuid
import anyio
import json
import shutil
import asyncio
from datetime import datetime, timedelta

from database import get_session, engine
from models import SearchSession, AuditLog, User, Candidate, CandidateImage, CandidateClip, CCTV, RealtimeCandidate
from schemas import SearchSessionRead, SearchCreate, SearchStartRequest, AICallbackRequest, CandidateRead, CCTVRead, SearchCompleteRequest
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

    new_session = SearchSession(
        search_id=request.search_id,
        user_id=current_user.id,
        raw_text=request.search_params.raw_text,
        cctvs=request.search_params.cctv_ids,
        search_start_time=start_time,
        search_end_time=end_time,
        request_time=datetime.now()
        # [피드백 반영] status 필드 할당 제거
    )
    db.add(new_session)
    db.add(AuditLog(user_id=current_user.id, user_name=current_user.username, action_type="SEARCH_START", resource="SEARCH", resource_id=request.search_id, details=f"탐색 시작: {request.search_params.raw_text}"))
    db.commit()

    # [테스트용 데모 로직] development 환경인 경우 가짜 데이터를 실시간처럼 쏴줍니다.
    if os.getenv("ENV", "development").lower() == "development":
        background_tasks.add_task(run_demo_search, request.search_id)

    return {"message": "Search started", "search_id": request.search_id}

async def run_demo_search(search_id: str):
    """
    [개발 모드 전용] 
    탐색 시작 후 몇 초 간격으로 데모 데이터(images/clips)를 전송하여
    실시간 수집 및 정렬 UI를 테스트할 수 있게 합니다.
    """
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
                    entry = RealtimeCandidate(event_uid=unique_uid, search_session_id=session.id, cctv_db_id=cctv.id if cctv else None, created_at=discovery_time)
                else:
                    entry = Candidate(event_uid=unique_uid, search_session_id=session.id, cctv_db_id=cctv.id if cctv else None, siglip_score=item["score"], created_at=discovery_time)
                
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
                        sim_entry = Candidate(event_uid=sim_uid, search_session_id=session.id, cctv_db_id=cctv.id if cctv else None, siglip_score=item["score"] - (i * 0.05), created_at=discovery_time - timedelta(minutes=i*10))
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
    return {"message": "Stopped", "search_id": search_id}

# --- AI 결과 수신 (콜백) ---

@router.post("/callback", response_model=dict)
async def ai_callback(
    data: str = Form(...), 
    image_file: Optional[UploadFile] = File(None), 
    video_file: Optional[UploadFile] = File(None), 
    db: Session = Depends(get_session)
):
    """ AI 분석 결과를 파일과 함께 백엔드로 전송하는 콜백 엔드포인트입니다. """
    try: cb = AICallbackRequest.parse_raw(data)
    except Exception as e: raise HTTPException(status_code=400, detail=str(e))
    
    session = db.exec(select(SearchSession).where(SearchSession.search_id == cb.search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")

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
        entry = RealtimeCandidate(event_uid=cb.event_uid, search_session_id=session.id, cctv_db_id=cctv_db_id, created_at=discovery_time)
    else:
        entry = Candidate(event_uid=cb.event_uid, search_session_id=session.id, cctv_db_id=cctv_db_id, siglip_score=cb.siglip_score, created_at=discovery_time)
    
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
            "cameraName": cctv_record.name if cctv_record else cb.cctv_id,
            "seen_at": discovery_time.isoformat(), 
            "similarity": cb.siglip_score if cb.priority == 2 else 0, 
            "thumbnailUrl": img_web, 
            "videoUrl": vid_web, 
            "duration": dur
        }
    }, search_id=cb.search_id) # 대상 세션 지정
    return {"message": "Recorded", "id": entry.id}

@router.post("/callback/complete", response_model=dict)
async def search_complete_callback(cb: SearchCompleteRequest, db: Session = Depends(get_session)):
    """
    메인 AI가 특정 탐색 세션의 분석 종료를 알리는 콜백 API입니다.
    종료 신호를 수신하면 즉시 웹소켓을 통해 프론트엔드에 알림을 보내어
    정렬 UI 활성화 및 자동 정렬을 유도합니다.
    """
    session = db.exec(select(SearchSession).where(SearchSession.search_id == cb.search_id)).first()
    if not session: raise HTTPException(status_code=404, detail="세션 없음")

    if cb.complete:
        # [탐색 종료 알림 브로드캐스트]
        # 해당 세션 참여자들에게만 종료 신호를 보냅니다.
        await manager.broadcast({
            "type": "search_complete", 
            "search_id": cb.search_id
        }, search_id=cb.search_id)
        return {"message": "Search completion broadcasted", "search_id": cb.search_id}
    
    return {"message": "No action taken", "search_id": cb.search_id}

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
    import httpx
    ENV = os.getenv("ENV", "development").lower()
    MAIN_AI_URL = os.getenv("MAIN_AI_URL", "http://localhost:5000")

    # 1. 기준 후보군 확인 (과거 또는 실시간 테이블에서 검색)
    candidate = db.get(Candidate, db_id)
    if not candidate:
        candidate = db.get(RealtimeCandidate, db_id)
        
    if not candidate:
        raise HTTPException(status_code=404, detail="기준 후보군을 찾을 수 없습니다. (ID: {})".format(db_id))

    # 2. 운영 환경: 외부 AI 엔진 실제 연동
    if ENV == "production":
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                # 메인 AI 엔진에 유사도 검색 요청 (event_uid 기반)
                response = await client.get(
                    f"{MAIN_AI_URL}/api/v1/search/similarity", 
                    params={"event_uid": candidate.event_uid}
                )
                
                # 에러 핸들링
                if response.status_code != 200:
                    raise HTTPException(status_code=502, detail="AI 엔진으로부터 응답을 받을 수 없습니다.")
                
                ai_results = response.json() # 예상 구조: List[CandidateRead] 호환 데이터
                
                # [데이터 유효성 검증 및 매핑 로직 추가 가능]
                # return parse_ai_response(ai_results)
                return ai_results

        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="AI 엔진 응답 시간 초과")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"유사도 검색 중 시스템 오류 발생: {str(e)}")

    # 3. 개발 환경: DB 데이터를 시연용으로 반환
    else:
        # 기준 후보가 있는 세션 내에서, 다른 후보군(가짜 데이터 포함)들을 유사한 순서로 반환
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
        return similar_items
