# --- 공통 의존성 관리 모듈 ---
# 설명: JWT 토큰 검증, 현재 사용자 인증, 권한 확인 등 API 보안의 핵심 기능을 담당합니다.

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlmodel import Session, select
from database import get_session
from models import User
from security import SECRET_KEY, ALGORITHM

# OAuth2 토큰 추출을 위한 스키마 설정 (로그인 엔드포인트와 연결)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_session)):
    """
    현재 요청을 보낸 사용자를 토큰 기반으로 인증합니다.
    매 요청마다 DB를 조회하여 사용자의 최신 상태(비활성화 여부 등)를 확인합니다.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="인증 정보를 확인할 수 없습니다.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # 1. JWT 토큰 디코딩
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # 2. DB에서 유저 정보 조회
    user = db.exec(select(User).where(User.username == username)).first()
    if user is None:
        raise credentials_exception
    
    # 3. [핵심] 실시간 계정 상태 확인
    # 관리자가 계정을 비활성화하는 즉시, 다음 API 요청에서 이 로직에 의해 차단됩니다.
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="비활성화된 계정입니다. 해당 리소스에 접근할 수 없습니다."
        )
    return user

def role_required(allowed_roles: list):
    """
    특정 권한(Role)을 가진 사용자만 접근할 수 있도록 제한하는 데코레이터 스타일 의존성입니다.
    예: role_required(["admin", "operator"])
    """
    def role_checker(current_user: User = Depends(get_current_user)):
        # 유저 테이블의 roles 컬럼은 콤마로 구분된 문자열(예: "admin,operator")
        user_roles = current_user.roles.split(",")
        
        # 허용된 역할 중 하나라도 포함되어 있는지 확인
        if not any(role in allowed_roles for role in user_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="이 작업을 수행할 권한이 없습니다."
            )
        return current_user
    return role_checker
