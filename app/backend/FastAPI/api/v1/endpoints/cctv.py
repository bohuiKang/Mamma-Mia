from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from typing import List

from database import get_session
from models import CCTV, AuditLog, User
from schemas import CCTVCreate, CCTVUpdate, CCTVRead
from dependencies import get_current_user, role_required

router = APIRouter()

@router.get("/", response_model=List[CCTVRead])
async def get_cctvs(db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """등록된 모든 CCTV 장비 리스트를 조회합니다."""
    cctvs = db.exec(select(CCTV)).all()
    # Pydantic 모델의 from_orm(또는 from_attributes)을 사용하여 CCTVRead 리스트로 변환
    return [CCTVRead.from_orm(c) for c in cctvs]

@router.post("/", response_model=CCTVRead)
async def create_cctv(cctv_in: CCTVCreate, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """새로운 CCTV 장비를 등록합니다. (관리자 권한 연동 가능)"""
    existing = db.exec(select(CCTV).where(CCTV.cctv_id == cctv_in.cctv_id)).first()
    if existing: 
        raise HTTPException(status_code=400, detail="이미 등록된 CCTV ID입니다.")
    
    new_cctv = CCTV(
        cctv_id=cctv_in.cctv_id, 
        label=cctv_in.label, 
        location=cctv_in.location, 
        cctv_url=cctv_in.cctv_url,
        x_pos=cctv_in.x_pos, 
        y_pos=cctv_in.y_pos, 
        is_active=cctv_in.is_active
    )
    db.add(new_cctv); db.flush()
    # 감사 로그 기록
    db.add(AuditLog(user_id=current_user.id, user_name=current_user.username, action_type="CREATE", resource="CCTV", resource_id=new_cctv.cctv_id, details=f"CCTV 등록: {new_cctv.label}"))
    db.commit(); db.refresh(new_cctv)
    return CCTVRead.from_orm(new_cctv)

@router.put("/{db_id}", response_model=CCTVRead)
async def update_cctv(db_id: int, cctv_in: CCTVUpdate, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """기존 CCTV 장비 정보를 수정합니다."""
    cctv = db.get(CCTV, db_id)
    if not cctv: raise HTTPException(status_code=404, detail="CCTV를 찾을 수 없습니다.")
    
    # 전달된 필드만 선택적으로 업데이트
    if cctv_in.label is not None: cctv.label = cctv_in.label
    if cctv_in.location is not None: cctv.location = cctv_in.location
    if cctv_in.cctv_url is not None: cctv.cctv_url = cctv_in.cctv_url
    if cctv_in.is_active is not None: cctv.is_active = cctv_in.is_active
    if cctv_in.x_pos is not None: cctv.x_pos = cctv_in.x_pos
    if cctv_in.y_pos is not None: cctv.y_pos = cctv_in.y_pos
    
    db.add(cctv); db.commit(); db.refresh(cctv)
    return CCTVRead.from_orm(cctv)

@router.delete("/{db_id}")
async def delete_cctv(db_id: int, db: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    """CCTV 장비를 삭제합니다."""
    cctv = db.get(CCTV, db_id)
    if not cctv: raise HTTPException(status_code=404, detail="CCTV를 찾을 수 없습니다.")
    
    cctv_id = cctv.cctv_id
    db.delete(cctv)
    # 감사 로그 기록
    db.add(AuditLog(user_id=current_user.id, user_name=current_user.username, action_type="DELETE", resource="CCTV", resource_id=cctv_id, details=f"CCTV 삭제: {cctv_id}"))
    db.commit()
    return {"message": "Deleted"}
