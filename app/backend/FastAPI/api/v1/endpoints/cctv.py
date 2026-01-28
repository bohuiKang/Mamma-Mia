from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from typing import List

from database import get_session
from models import Camera, AuditLog, User
from schemas import CameraCreate, CameraUpdate, CameraRead
from dependencies import get_current_user, role_required

router = APIRouter()

@router.get("/", response_model=List[CameraRead])
async def get_cctvs(db: Session = Depends(get_session)):
    cameras = db.exec(select(Camera)).all()
    # Explicitly convert to schema to use the validator
    return [CameraRead.from_orm(c) for c in cameras]

@router.get("/{db_id}", response_model=CameraRead)
async def get_cctv(db_id: int, db: Session = Depends(get_session)):
    camera = db.get(Camera, db_id)
    if not camera:
        raise HTTPException(status_code=404, detail="CCTV not found")
    return CameraRead.from_orm(camera)

@router.post("/", response_model=CameraRead)
async def create_cctv(
    camera_in: CameraCreate, 
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    # Mapping frontend names to DB names
    existing = db.exec(select(Camera).where(Camera.camera_id == camera_in.cctv_id)).first()
    if existing:
        raise HTTPException(status_code=400, detail="CCTV ID already exists")
    
    # Manual Mapping to Model
    camera = Camera(
        camera_id=camera_in.cctv_id,
        label=camera_in.name,
        location=camera_in.location_name,
        rtsp_url=camera_in.stream_url,
        latitude=camera_in.latitude,
        longitude=camera_in.longitude,
        x_pos=camera_in.x_pos,
        y_pos=camera_in.y_pos,
        is_active=camera_in.is_active
    )
    db.add(camera)
    db.flush() 

    # 監査ログ
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="CREATE",
        resource="CCTV",
        resource_id=camera.camera_id,
        details=f"Created CCTV: {camera.label} ({camera.camera_id})"
    )
    db.add(audit)
    db.commit()
    db.refresh(camera)
    return CameraRead.from_orm(camera)

@router.put("/{db_id}", response_model=CameraRead)
async def update_cctv(
    db_id: int, 
    camera_in: CameraUpdate, 
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    camera = db.get(Camera, db_id)
    if not camera:
        raise HTTPException(status_code=404, detail="CCTV not found")
    
    # Update fields with mapping
    if camera_in.name is not None:
        camera.label = camera_in.name
    if camera_in.location_name is not None:
        camera.location = camera_in.location_name
    if camera_in.stream_url is not None:
        camera.rtsp_url = camera_in.stream_url
    if camera_in.is_active is not None:
        camera.is_active = camera_in.is_active
    if camera_in.latitude is not None:
        camera.latitude = camera_in.latitude
    if camera_in.longitude is not None:
        camera.longitude = camera_in.longitude
    if camera_in.x_pos is not None:
        camera.x_pos = camera_in.x_pos
    if camera_in.y_pos is not None:
        camera.y_pos = camera_in.y_pos
    
    # 監査ログ
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="UPDATE",
        resource="CCTV",
        resource_id=camera.camera_id,
        details=f"Updated CCTV {camera.camera_id}."
    )
    db.add(camera)
    db.add(audit)
    db.commit()
    db.refresh(camera)
    return CameraRead.from_orm(camera)

@router.delete("/{db_id}")
async def delete_cctv(
    db_id: int, 
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user)
):
    camera = db.get(Camera, db_id)
    if not camera:
        raise HTTPException(status_code=404, detail="CCTV not found")
    
    cam_id = camera.camera_id
    db.delete(camera)
    
    # 監査ログ
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="DELETE",
        resource="CCTV",
        resource_id=cam_id,
        details=f"Deleted CCTV: {cam_id}"
    )
    db.add(audit)
    db.commit()
    return {"message": "CCTV deleted successfully"}

