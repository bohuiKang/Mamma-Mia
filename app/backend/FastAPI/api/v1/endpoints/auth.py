# --- 인증 및 권한 관리 모듈 ---
# 설명: 로그인 처리, JWT 토큰 발급 및 계정 보안 관련 엔드포인트를 제공합니다.

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select
from datetime import timedelta

from database import get_session
from models import User, AuditLog
from schemas import LoginRequest, Token, UserRead, UserCreate
from security import verify_password, create_access_token, get_password_hash
from security import ACCESS_TOKEN_EXPIRE_MINUTES

router = APIRouter()

@router.post("/login", response_model=Token)
def login(request: LoginRequest, db: Session = Depends(get_session)):
    """
    사용자 로그인을 처리하고 JWT 액세스 토큰을 발급합니다.
    - 아이디/비밀번호 검증
    - 계정 활성화 여부 확인
    - 감사 로그(Audit Log) 기록
    """
    # 1. DB에서 사용자 조회
    user = db.exec(select(User).where(User.username == request.username)).first()
    
    # 2. 사용자 존재 여부 및 비밀번호 검증
    if not user or not verify_password(request.password, user.password_hash):
        # 로그인 실패 시 보안을 위해 상세 이유 대신 공통 메시지 반환 및 감사 로그 기록
        audit_log = AuditLog(
            user_name=request.username,
            action_type="LOGIN",
            resource="AUTH",
            resource_id="LOGIN_FAILED",
            details=f"로그인 실패: 아이디 누락 또는 비밀번호 불일치 (Target: {request.username})"
        )
        db.add(audit_log)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="아이디 또는 비밀번호가 일치하지 않습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # 3. 계정이 비활성화 상태인 경우 로그인 차단
    if not user.is_active:
        audit_log = AuditLog(
            user_id=user.id,
            user_name=user.username,
            action_type="LOGIN",
            resource="AUTH",
            resource_id="LOGIN_DISABLED",
            details=f"비활성 계정 로그인 시도 차단: {user.username}"
        )
        db.add(audit_log)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="비활성화된 계정입니다. 관리자에게 문의하세요."
        )
    
    # 4. JWT 액세스 토큰 생성
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "roles": user.roles}, 
        expires_delta=access_token_expires
    )
    
    # 5. 로그인 성공 감사 로그 기록
    audit_entry = AuditLog(
        user_id=user.id,
        user_name=user.username,
        action_type="LOGIN",
        resource="AUTH",
        resource_id="LOGIN_SUCCESS",
        details=f"로그인 성공: {user.username}"
    )
    db.add(audit_entry)
    db.commit()

    # 6. 토큰 및 사용자 정보 반환
    return {
        "access_token": access_token, 
        "token_type": "bearer",
        "user": user
    }

