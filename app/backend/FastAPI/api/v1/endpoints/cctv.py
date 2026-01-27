from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from typing import List
from database import get_session
from models import CCTV, User
from schemas import CCTVCreate, CCTVUpdate, CCTVRead
from dependencies import get_current_user, role_required

router = APIRouter()

@router.get("/", response_model=List[CCTVRead])
def read_cctvs(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    cctvs = db.exec(select(CCTV).offset(skip).limit(limit)).all()
    return cctvs

@router.get("/{cctv_id}", response_model=CCTVRead)
def read_cctv(
    cctv_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    cctv = db.get(CCTV, cctv_id)
    if not cctv:
        raise HTTPException(status_code=404, detail="CCTV not found")
    return cctv

@router.post("/", response_model=CCTVRead)
def create_cctv(
    cctv: CCTVCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user) # In a real app, restrict to admin
):
    # Check for duplicate logical ID
    existing_cctv = db.exec(select(CCTV).where(CCTV.cctv_id == cctv.cctv_id)).first()
    if existing_cctv:
        raise HTTPException(status_code=400, detail="CCTV ID already exists")

    db_cctv = CCTV.model_validate(cctv)
    db.add(db_cctv)
    db.commit()
    db.refresh(db_cctv)
    return db_cctv

@router.put("/{cctv_id}", response_model=CCTVRead)
def update_cctv(
    cctv_id: int,
    cctv_update: CCTVUpdate,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    existing_cctv = db.get(CCTV, cctv_id)
    if not existing_cctv:
        raise HTTPException(status_code=404, detail="CCTV not found")

    cctv_data = cctv_update.dict(exclude_unset=True)
    for key, value in cctv_data.items():
        setattr(existing_cctv, key, value)

    db.add(existing_cctv)
    db.commit()
    db.refresh(existing_cctv)
    return existing_cctv

@router.delete("/{cctv_id}")
def delete_cctv(
    cctv_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    cctv = db.get(CCTV, cctv_id)
    if not cctv:
        raise HTTPException(status_code=404, detail="CCTV not found")
    
    db.delete(cctv)
    db.commit()
    return {"message": "CCTV deleted successfully"}
