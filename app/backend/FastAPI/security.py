import os
import hashlib
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from dotenv import load_dotenv

# .env 파일에서 설정 불러오기
load_dotenv()

# JWT 보안 설정 (운영 환경에서는 반드시 환경변수로 SECRET_KEY를 설정해야 함)
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    # SECRET_KEY가 없으면 시스템 기동을 차단하거나 보안 수준이 낮은 기본값 사용 (경고)
    SECRET_KEY = "mia-search-super-secret-key-12345"

ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480")) # 기본 8시간

# 비밀번호 해싱을 위한 컨텍스트 설정 (bcrypt 알고리즘 사용)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """평문 비밀번호와 해싱된 비밀번호가 일치하는지 검증합니다."""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """비밀번호를 해싱하여 데이터베이스 저장용 문자열로 변환합니다."""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    로그인 성공 시 클라이언트에 전달할 JWT 액세스 토큰을 생성합니다.
    토큰 내부에는 사용자 식별 정보(sub)와 만료 시간(exp)이 담깁니다.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str):
    """JWT 토큰의 유효성을 검증하고 페이로드를 복호화합니다."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

# --- API 연동 및 콜백 토큰 보안 전용 (SHA-256) ---
# [피드백 반영] 비밀번호용 bcrypt는 의도적으로 연산이 느려 대량 호출(AI 콜백) 시 CPU 부하가 큼.
# 따라서 세션별 고정 토큰 검증에는 상대적으로 빠른 SHA-256을 사용함.

def hash_token(token: str) -> str:
    """세션 인증용 임시 토큰을 SHA-256으로 해싱합니다."""
    return hashlib.sha256(token.encode()).hexdigest()

def verify_token_hash(token: str, hashed_token: str) -> bool:
    """전달받은 평문 토큰을 해싱하여 DB에 저장된 해시값과 비교합니다."""
    if not token or not hashed_token:
        return False
    return hash_token(token) == hashed_token

