from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from typing import List, Optional
import os
import uuid
from datetime import datetime, timedelta
import shutil

from database import get_session
from models import SearchSession, AuditLog, User, Candidate, CandidateImage, CandidateClip, CCTV
from schemas import SearchSessionRead, SearchCreate, SearchStartRequest, AICallbackRequest, CandidateRead, CCTVRead, CandidateClipRead, CandidateImageRead
from dependencies import get_current_user

router = APIRouter()

@router.get("/history")
async def get_search_history(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    **[사용자 전용]** 과거 탐색 이력 리스트를 조회합니다.
    """
    try:
        statement = select(SearchSession).where(SearchSession.user_id == current_user.id).order_by(SearchSession.created_at.desc())
        sessions = db.exec(statement).all()
        
        result = []
        for s in sessions:
            # Pydantic schema expects 'filters' which is not in the model
            session_dict = s.dict()
            session_dict["filters"] = {
                "start_time": s.search_start_time.isoformat() if s.search_start_time else None,
                "end_time": s.search_end_time.isoformat() if s.search_end_time else None,
                "cctv_ids": s.cctvs if s.cctvs else []
            }
            # Manually map to include required fields
            result.append(session_dict)
            
        return result
    except Exception as e:
        print(f"Error in get_search_history: {e}")
        return []

@router.post("/", response_model=dict)
async def create_search_session(
    search_in: SearchCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    **[사용자 전용]** 새로운 탐색 세션을 생성합니다. (준비 단계)
    """
    prompt = search_in.prompt or search_in.raw_text
    new_session = SearchSession(
        search_id=str(uuid.uuid4()),
        user_id=current_user.id,
        prompt=prompt,
        search_start_time=datetime.now(),
        status="created"
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return {"message": "Session created", "search_id": new_session.search_id}

@router.post("/start", response_model=dict)
async def start_search(
    request: SearchStartRequest,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    **[사용자 전용]** AI 미아 탐색 작업을 실시간으로 시작합니다. 
    템플릿 파일을 복사하여 탐색 결과를 시뮬레이션합니다.
    """
    # search_id가 "template"인 경우 방어 (폴더 삭제 방지)
    if "template" in request.search_id.lower():
        raise HTTPException(status_code=400, detail="Invalid search_id")

    existing = db.exec(select(SearchSession).where(SearchSession.search_id == request.search_id)).first()
    if existing:
        return {"message": "Using existing search session", "search_id": request.search_id}

    # 시간 분석 (KST 기준)
    try:
        start_time = datetime.fromisoformat(request.search_params.time_range.start_time.replace('Z', '+00:00')) if request.search_params.time_range.start_time else datetime.now()
        end_time = datetime.fromisoformat(request.search_params.time_range.end_time.replace('Z', '+00:00')) if request.search_params.time_range.end_time else datetime.now()
    except Exception:
        start_time = datetime.now()
        end_time = datetime.now()

    new_session = SearchSession(
        search_id=request.search_id,
        user_id=current_user.id,
        prompt=request.search_params.raw_text,
        cctvs=request.search_params.cctv_ids,
        search_start_time=start_time,
        search_end_time=end_time,
        status="running"
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    # 템플릿 복사 (storage/candidates/template -> storage/candidates/{search_id})
    # [데모용] 탐색 결과 클립 및 이미지 시뮬레이션을 위한 템플릿 파일 복사
    # 실제 운영 환경에서는 AI 분석 엔진이 생성한 결과 파일이 해당 경로에 직접 저장되어야 합니다.
    template_path = os.path.abspath(os.path.join("storage", "candidates", "template"))
    target_path = os.path.abspath(os.path.join("storage", "candidates", request.search_id))
    
    if os.path.exists(template_path):
        try:
            # 기존 결과 폴더가 있으면 삭제 후 템플릿 복사 (매 탐색마다 새로운 결과 시뮬레이션)
            if os.path.exists(target_path):
                shutil.rmtree(target_path)
            shutil.copytree(template_path, target_path)
            print(f"[DEMO] Template files copied to: {target_path}")
        except Exception as e:
            print(f"[DEMO] File copy error: {e}")
    else:
        # 템플릿 파일이 없는 경우 경고 (PoC 환경 설정 확인 필요)
        print(f"[WARNING] Demo template path not found: {template_path}")

    # 데모 결과 데이터 주입
    cctv_list = db.exec(select(CCTV)).all()
    if not cctv_list:
        return {"message": "No CCTVs found", "search_id": request.search_id}

    # 파일명 매핑 규칙 (CAM01 -> 001, CAM02 -> 002, CAM03 -> 003)
    cctv_mapping = {
        "CAM01": "001",
        "CAM02": "002",
        "CAM03": "003"
    }

    search_base_time = start_time if start_time else datetime.now()
    
    # 선택된 또는 상위 3개 CCTV에 대해 결과 생성
    for i in range(min(3, len(cctv_list))):
        cctv = cctv_list[i]
        suffix = cctv_mapping.get(cctv.cctv_id, "001")
        
        discovery_time = search_base_time - timedelta(minutes=(i * 10) + 10)
        score = 0.98 - (i * 0.05)
        
        candidate = Candidate(
            candidate_uuid=f"cand-{request.search_id}-{i}",
            search_session_id=new_session.id,
            cctv_id=cctv.cctv_id,
            seen_at=discovery_time,
            top_score=score
        )
        db.add(candidate)
        db.flush()

        # [데모용] 하드코딩된 이미지 및 클립 파일명 매핑
        # TODO: 실제 연동 시 AI 엔진에서 생성된 유니크한 파일명을 DB에 기록하도록 수정 필요
        img_name = f"{cctv.cctv_id}_EVT20260129_{suffix}.jpg"
        clip_name = f"{cctv.cctv_id}_EVT20260129_{suffix}.mp4"

        db.add(CandidateImage(
            candidate_id=candidate.id,
            person_uid="DEMO_USER_001", # 실제 환경에서는 분석된 객체 ID 사용
            image_path=f"/storage/candidates/{request.search_id}/images/{img_name}",
            similarity_score=score
        ))
        
        db.add(CandidateClip(
            candidate_id=candidate.id,
            clip_path=f"/storage/candidates/{request.search_id}/clips/{clip_name}",
            clip_start_time=discovery_time - timedelta(seconds=5),
            clip_end_time=discovery_time + timedelta(seconds=5),
            duration_sec=10.0
        ))

    db.commit()

    # 감사 로그
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="SEARCH_START",
        resource="SEARCH",
        resource_id=request.search_id,
        details=f"탐색 시작(데모): {request.search_params.raw_text}"
    )
    db.add(audit)
    db.commit()

    return {"message": "Search started", "search_id": request.search_id}

@router.post("/stop", response_model=dict)
async def stop_search(
    request: dict,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    **[사용자 전용]** 현재 진행 중인 탐색 작업을 중단합니다. 
    단말기(Edge)에 중단 명령을 전송하고 감사 로그를 남깁니다.
    """
    search_id = request.get("search_id")
    if not search_id:
        raise HTTPException(status_code=400, detail="search_id가 필요합니다.")

    session = db.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다.")

    # 1. 세션 상태 업데이트
    session.status = "stopped"
    db.add(session)

    # 2. 단말기(Edge)로 중단 요청 전송 시뮬레이션
    print(f"[EDGE] Stop request sent to edge devices for session: {search_id}")

    # 3. 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="SEARCH_STOP",
        resource="SEARCH",
        resource_id=search_id,
        details=f"탐색 중단 요청: {session.prompt}"
    )
    db.add(audit)
    db.commit()

    return {"message": "Search stop request processed", "search_id": search_id}

@router.post("/callback", response_model=dict)
async def ai_callback(
    data: AICallbackRequest,
    db: Session = Depends(get_session)
):
    """
    **[AI 엔진 전용]** AI 분석 결과(Candidate)를 시스템에 등록합니다.
    """
    session = db.exec(select(SearchSession).where(SearchSession.search_id == data.search_id)).first()
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다.")

    if data.priority != 2:
        return {"message": "Skipped", "priority": data.priority}

    os.makedirs(f"storage/candidates/{data.search_id}/images", exist_ok=True)
    os.makedirs(f"storage/candidates/{data.search_id}/clips", exist_ok=True)

    new_candidate = Candidate(
        candidate_uuid=data.event_uid,
        search_session_id=session.id,
        cctv_id=data.cctv_id,
        seen_at=data.timestamp,
        top_score=data.top_score
    )
    db.add(new_candidate)
    db.flush()

    image_path = f"/storage/candidates/{data.search_id}/images/{data.event_uid}.jpg"
    db.add(CandidateImage(
        candidate_id=new_candidate.id,
        person_uid=data.person_uid,
        image_path=image_path,
        similarity_score=data.top_score
    ))

    clip_path = f"/storage/candidates/{data.search_id}/clips/{data.event_uid}.mp4"
    db.add(CandidateClip(
        candidate_id=new_candidate.id,
        clip_path=clip_path
    ))

    db.commit()
    return {"message": "Recorded", "candidate_id": new_candidate.id}

@router.get("/candidates/{search_id}", response_model=List[CandidateRead])
async def list_candidates(
    search_id: str,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    **[사용자 전용]** 특정 탐색 세션에서 발견된 모든 후보군 리스트를 조회합니다.
    """
    session = db.exec(select(SearchSession).where(SearchSession.search_id == search_id)).first()
    if not session:
        raise HTTPException(status_code=404, detail="세션을 찾을 수 없습니다.")
    
    from sqlalchemy.orm import selectinload, joinedload
    statement = select(Candidate).where(Candidate.search_session_id == session.id).options(
        joinedload(Candidate.cctv),
        selectinload(Candidate.images),
        selectinload(Candidate.clips)
    ).order_by(Candidate.top_score.desc())
    candidates = db.exec(statement).unique().all()
    return candidates

@router.get("/candidate/{candidate_id}", response_model=CandidateRead)
async def get_candidate_detail(
    candidate_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    **[사용자 전용]** 특정 후보군(Candidate)의 상세 정보를 조회합니다.
    """
    from sqlalchemy.orm import selectinload
    statement = select(Candidate).where(Candidate.id == candidate_id).options(
        selectinload(Candidate.cctv),
        selectinload(Candidate.images),
        selectinload(Candidate.clips)
    )
    candidate = db.exec(statement).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="후보군을 찾을 수 없습니다.")
    return candidate
@router.get("/candidates/similarity/{candidate_id}", response_model=List[CandidateRead])
async def get_similar_candidates(
    candidate_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    **[사용자 전용]** 특정 후보와 유사한 객체들(동일 인물 추정)을 조회합니다. 
    AI가 분석한 `person_uid`를 기준으로 그룹화된 결과를 반환합니다.
    """
    from sqlalchemy.orm import selectinload, joinedload
    
    # 1. 대상 후보 조회
    statement = select(Candidate).where(Candidate.id == candidate_id).options(
        selectinload(Candidate.images)
    )
    target_candidate = db.exec(statement).first()
    
    if not target_candidate:
        raise HTTPException(status_code=404, detail="후보를 찾을 수 없습니다.")
    
    # [데모용 시뮬레이션] person_uid 확인 및 할당
    # TODO: 실제 운영 환경에서는 AI 분석 엔진(Main AI)으로부터 전달받은 
    # 고유 객체 식별자(person_uid)가 DB에 사전에 기록되어 있어야 합니다.
    # 현재는 PoC 데모를 위해 고유 식별자가 없는 경우 임시로 할당하는 로직을 사용합니다.
    first_image = target_candidate.images[0] if target_candidate.images else None
    if not first_image:
        return []
        
    person_uid = first_image.person_uid
    
    # 데모용 임시 로직: 특정 식별자가 없는 경우 후보 ID를 기반으로 그룹화 시뮬레이션
    if not person_uid or person_uid == "DEMO_USER_001":
        # 짝수/홀수 ID를 기준으로 같은 인물로 그룹화하는 데모용 규칙
        print(f"[DEMO] Assigning temporary person_uid for candidate_id: {candidate_id}")
        person_uid = f"PERSON_{candidate_id % 2}" 
        first_image.person_uid = person_uid
        db.add(first_image)
        db.commit()
    
    # 3. 동일한 person_uid를 가진 모든 후보 조회
    # CandidateImage -> Candidate -> (CCTV, Images, Clips)
    statement = select(Candidate).join(CandidateImage).where(
        CandidateImage.person_uid == person_uid
    ).options(
        joinedload(Candidate.cctv),
        selectinload(Candidate.images),
        selectinload(Candidate.clips)
    ).order_by(Candidate.seen_at.asc()) # 시간순 정렬
    
    results = db.exec(statement).unique().all()
    return results
