# --- 관리자 전용 계정 관리 모듈 ---
# 설명: 관리자 권한을 가진 사용자가 시스템 사용자(운영자 등)를 관리(조회, 생성, 수정, 삭제)하는 기능을 제공합니다.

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
    """DB 모델 객체를 관리자용 응답 스키마 형식으로 변환합니다."""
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
    """시스템의 전체 사용자 목록을 조회합니다. (관리자 권한 필요)"""
    users = db.exec(select(User)).all()
    return [format_user_for_admin(user) for user in users]

@router.post("/users", response_model=AdminUserRead)
def create_user(
    user_data: AdminUserCreate,
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    """
    새로운 시스템 사용자를 생성합니다. (관리자 권한 필요)
    - 비밀번호 미입력 시 임의의 비밀번호 자동 생성
    - 사용자 중복 여부 확인
    - 생성 이력을 감사 로그에 기록
    """
    # 1. 중복 확인
    existing_user = db.exec(select(User).where(User.username == user_data.username)).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="이미 존재하는 사용자명입니다.")
    
    # 2. 비밀번호 처리 (입력값이 없으면 12자리 랜덤 생성)
    password = user_data.password
    if not password:
        alphabet = string.ascii_letters + string.digits
        password = ''.join(secrets.choice(alphabet) for i in range(12))
        
    # 3. 사용자 객체 생성 및 저장
    new_user = User(
        username=user_data.username,
        password_hash=get_password_hash(password),
        roles=",".join(user_data.roles),
        is_active=True
    )
    db.add(new_user)
    db.flush()
    
    # 4. 관리자 작업 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=new_user.username,
        details=f"사용자 생성: {user_data.username} (초기 권한: {new_user.roles})"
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
    """
    기존 사용자의 정보(권한, 활성화 상태)를 수정합니다. (관리자 권한 필요)
    """
    # 1. 대상 사용자 조회
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    
    # 2. 정보 업데이트 (is_active 필드 및 roles 필드)
    if user_update.is_active is not None:
        user.is_active = user_update.is_active
    
    if user_update.roles is not None:
        user.roles = ",".join(user_update.roles)
        
    db.add(user)
    
    # 3. 관리자 작업 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=user.username,
        details=f"사용자 정보 수정: {user.username} (활성상태: {user.is_active}, 권한: {user.roles})"
    )
    db.add(audit)
    
    # 4. 변경 사항 최종 확정 (Commit)
    db.commit()
    db.refresh(user)
    return format_user_for_admin(user)

@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    """특정 사용자 계정을 삭제합니다. (자기 자신은 삭제 불가)"""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    
    # 자기 자신 삭제 방지 로직
    if user.username == current_user.username:
        raise HTTPException(status_code=400, detail="자기 자신을 삭제할 수 없습니다.")
        
    username = user.username
    db.delete(user)
    
    # 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=username,
        details=f"사용자 삭제: {username}"
    )
    db.add(audit)
    
    db.commit()
    return {"message": "계정이 삭제되었습니다."}

@router.post("/users/{user_id}/reset-password")
def reset_password(
    user_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(role_required(["admin"]))
):
    """사용자의 비밀번호를 임의의 값으로 초기화합니다."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    
    # 새로운 12자리 랜덤 비밀번호 생성
    alphabet = string.ascii_letters + string.digits
    new_password = ''.join(secrets.choice(alphabet) for i in range(12))
    
    user.password_hash = get_password_hash(new_password)
    db.add(user)
    
    # 감사 로그 기록
    audit = AuditLog(
        user_id=current_user.id,
        user_name=current_user.username,
        action_type="ADMIN_ACTION",
        resource="USER",
        resource_id=user.username,
        details=f"비밀번호 초기화: {user.username}"
    )
    db.add(audit)
    
    db.commit()
    return {"new_password": new_password}
