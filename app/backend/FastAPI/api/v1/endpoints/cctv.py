from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from typing import List

from database import get_session
from models import CCTV, AuditLog, User
from schemas import CCTVCreate, CCTVUpdate, CCTVRead
from dependencies import get_current_user, role_required

router = APIRouter()

@router.get("/", response_model=List[CCTVRead])
async def get_cctvs(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    전체 CCTV 목록을 조회합니다.
    """
    cctvs = db.exec(select(CCTV)).all()
    # CCTVRead schema's from_model validator will handle the mapping
    return [CCTVRead.from_orm(c) for c in cctvs]

@router.get("/{db_id}", response_model=CCTVRead)
async def get_cctv(
    db_id: int, 
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    특정 CCTV의 상세 정보를 조회합니다.
    """
    cctv = db.get(CCTV, db_id)
    if not cctv:
        raise HTTPException(status_code=404, detail="CCTV를 찾을 수 없습니다.")
    return CCTVRead.from_orm(cctv)

@router.post("/", response_model=CCTVRead)
async def create_cctv(
    cctv_in: CCTVCreate, 
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    새로운 CCTV를 등록합니다.
    """
    # 중복 체크 (논리 ID 기반)
    existing = db.exec(select(CCTV).where(CCTV.cctv_id == cctv_in.cctv_id)).first()
    if existing:
        raise HTTPException(status_code=400, detail="이미 존재하는 CCTV ID입니다.")
    
    # CCTVCreate 스키마에서 모델로 변환 (alias mapping 처리 대행)
    # manual mapping for clarity due to aliases
    new_cctv = CCTV(
        cctv_id=cctv_in.cctv_id,
        label=cctv_in.name,
        location=cctv_in.location_name,
        rtsp_url=cctv_in.stream_url,
        x_pos=cctv_in.x_pos,
        y_pos=cctv_in.y_pos,
        is_active=cctv_in.is_active
    )
    db.add(new_cctv)
    db.flush() 

    # 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="CREATE",
        resource="CCTV",
        resource_id=new_cctv.cctv_id,
        details=f"CCTV 등록: {new_cctv.label} ({new_cctv.cctv_id})"
    )
    db.add(audit)
    db.commit()
    db.refresh(new_cctv)
    return CCTVRead.from_orm(new_cctv)

@router.put("/{db_id}", response_model=CCTVRead)
async def update_cctv(
    db_id: int, 
    cctv_in: CCTVUpdate, 
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    CCTV 정보를 수정합니다.
    """
    cctv = db.get(CCTV, db_id)
    if not cctv:
        raise HTTPException(status_code=404, detail="CCTV를 찾을 수 없습니다.")
    
    # 필드 업데이트 (alias mapping 고려)
    if cctv_in.name is not None:
        cctv.label = cctv_in.name
    if cctv_in.location_name is not None:
        cctv.location = cctv_in.location_name
    if cctv_in.stream_url is not None:
        cctv.rtsp_url = cctv_in.stream_url
    if cctv_in.is_active is not None:
        cctv.is_active = cctv_in.is_active
    if cctv_in.x_pos is not None:
        cctv.x_pos = cctv_in.x_pos
    if cctv_in.y_pos is not None:
        cctv.y_pos = cctv_in.y_pos
    
    # 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="UPDATE",
        resource="CCTV",
        resource_id=cctv.cctv_id,
        details=f"CCTV 수정: {cctv.cctv_id}"
    )
    db.add(cctv)
    db.add(audit)
    db.commit()
    db.refresh(cctv)
    return CCTVRead.from_orm(cctv)

@router.delete("/{db_id}")
async def delete_cctv(
    db_id: int, 
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    """
    CCTV를 삭제합니다.
    """
    cctv = db.get(CCTV, db_id)
    if not cctv:
        raise HTTPException(status_code=404, detail="CCTV를 찾을 수 없습니다.")
    
    cctv_id = cctv.cctv_id
    db.delete(cctv)
    
    # 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="DELETE",
        resource="CCTV",
        resource_id=cctv_id,
        details=f"CCTV 삭제: {cctv_id}"
    )
    db.add(audit)
    db.commit()
    return {"message": "CCTV가 성공적으로 삭제되었습니다."}
