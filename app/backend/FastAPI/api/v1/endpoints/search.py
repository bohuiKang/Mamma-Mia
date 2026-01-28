from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from typing import List, Optional
import uuid
from datetime import datetime

from database import get_session
from models import SearchSession, AuditLog, User
from schemas import SearchSessionRead, SearchCreate
from dependencies import get_current_user

router = APIRouter()

@router.post("/", response_model=dict)
async def create_search_session(
    search_in: SearchCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    새로운 검색 세션을 생성하고 검색 로그를 기록합니다.
    """
    # 프론트엔드에서 제공하는 다양한 키(raw_text, prompt 등)에서 데이터 추출
    prompt = search_in.raw_text or search_in.prompt
    cameras = search_in.cctv_ids or search_in.cameras or []
    start_time_str = search_in.start_time
    end_time_str = search_in.end_time
    
    # ISO 형식의 시간 문자열을 datetime 객체로 변환 (Z 접미사 처리 포함)
    start_time = None
    if start_time_str:
        try:
            start_time = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))
        except ValueError:
            # 시간 형식이 올바르지 않을 경우 무시
            pass
            
    end_time = None
    if end_time_str:
        try:
            end_time = datetime.fromisoformat(end_time_str.replace('Z', '+00:00'))
        except ValueError:
            pass

    # 고유한 세션 ID 생성 및 검색 세션 레코드 준비
    session_id = str(uuid.uuid4())
    new_session = SearchSession(
        search_id=session_id,
        user_id=current_user.id,
        prompt=prompt,
        cameras=cameras,
        search_start_time=start_time,
        search_end_time=end_time,
        status="completed"
    )
    db.add(new_session)
    
    # 감사 로그(Audit Log) 기록: 사용자의 검색 행위를 추적하기 위함
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="SEARCH",
        resource="SEARCH",
        resource_id=session_id,
        details=f"User searched with prompt: {prompt[:50] if prompt else 'N/A'}..."
    )
    db.add(audit)
    
    # 변경 사항을 데이터베이스에 반영
    db.commit()
    
    return {"search_id": session_id, "status": "Search log recorded"}

@router.get("/history", response_model=List[SearchSessionRead])
async def get_search_history(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    현재 로그인한 사용자의 최근 검색 이력을 조회합니다.
    """
    # 현재 사용자의 검색 세션을 최신순(created_at 내림차순)으로 조회
    statement = select(SearchSession).where(SearchSession.user_id == current_user.id).order_by(SearchSession.created_at.desc())
    sessions = db.exec(statement).all()
    
    # 프론트엔드(특히 store.ts)에서 요구하는 데이터 구조로 변환
    # 데이터베이스 모델에는 'cameras'로 저장되어 있으나, 프론트엔드는 'filters' 객체 내의 'cctv_ids'를 기대함
    results = []
    for s in sessions:
        s_dict = s.dict()
        s_dict["filters"] = {
            "cctv_ids": s.cameras,
            "start_time": s.search_start_time.isoformat() if s.search_start_time else None,
            "end_time": s.search_end_time.isoformat() if s.search_end_time else None
        }
        results.append(s_dict)
        
    return results

