from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from database import get_session
from models import User, AuditLog
from schemas import AdminUserRead, AdminUserCreate, AdminUserUpdate
from dependencies import role_required, get_current_user
from security import get_password_hash
from typing import List
import secrets
import string

router = APIRouter()

def format_user_for_admin(user: User) -> AdminUserRead:
    return AdminUserRead(
        id=user.id,
        username=user.username,
        roles=user.roles.split(",") if user.roles else [],
        status="active" if user.is_active else "inactive",
        is_active=user.is_active,
        created_at=user.created_at
    )

@router.get("/users", response_model=List[AdminUserRead])
def get_users(
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    users = db.exec(select(User)).all()
    return [format_user_for_admin(user) for user in users]

@router.post("/users", response_model=AdminUserRead)
def create_user(
    user_data: AdminUserCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    existing_user = db.exec(select(User).where(User.username == user_data.username)).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="이미 존재하는 사용자명입니다.")
    
    password = user_data.password
    if not password:
        # Generate random password if not provided
        alphabet = string.ascii_letters + string.digits
        password = ''.join(secrets.choice(alphabet) for i in range(12))
        
    new_user = User(
        username=user_data.username,
        password_hash=get_password_hash(password),
        roles=",".join(user_data.roles),
        is_active=True
    )
    db.add(new_user)
    db.flush()
    
    # Audit log (Aligned with AuditLog model)
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=new_user.username,
        details=f"Created user: {user_data.username}"
    )
    db.add(audit)
    
    db.commit()
    db.refresh(new_user)
    
    return format_user_for_admin(new_user)

@router.patch("/users/{user_id}", response_model=AdminUserRead)
def update_user(
    user_id: int,
    user_update: AdminUserUpdate,
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    
    if user_update.status is not None:
        user.is_active = (user_update.status == "active")
    
    if user_update.roles is not None:
        user.roles = ",".join(user_update.roles)
        
    db.add(user)
    
    # Audit log
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=user.username,
        details=f"Updated user: {user.username} (Roles: {user.roles}, Active: {user.is_active})"
    )
    db.add(audit)
    
    db.commit()
    db.refresh(user)
    return format_user_for_admin(user)

@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    
    if user.username == current_user.username:
        raise HTTPException(status_code=400, detail="자기 자신을 삭제할 수 없습니다.")
        
    username = user.username
    db.delete(user)
    
    # Audit log
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=username,
        details=f"Deleted user: {username}"
    )
    db.add(audit)
    
    db.commit()
    return {"message": "User deleted successfully"}

@router.post("/users/{user_id}/reset-password")
def reset_password(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    
    alphabet = string.ascii_letters + string.digits
    new_password = ''.join(secrets.choice(alphabet) for i in range(12))
    
    user.password_hash = get_password_hash(new_password)
    db.add(user)
    
    # Audit log
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=user.username,
        details=f"Reset password for user: {user.username}"
    )
    db.add(audit)
    
    db.commit()
    return {"new_password": new_password}
