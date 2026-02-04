import os
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from dotenv import load_dotenv

load_dotenv()

# SECRET_KEY should be set in environment variables for security.
# The default value is only for development convenience.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    # In a real production environment, you should raise an error or use a more secure fallback.
    SECRET_KEY = "mia-search-super-secret-key-12345"
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

# --- API 토큰 보안 전용 (SHA-256) ---
# [피드백 반영] 비밀번호용 bcrypt보다 연산이 빠른 SHA-256을 사용하여 AI 콜백 부하를 줄임
import hashlib

def hash_token(token: str) -> str:
    """API 토큰을 SHA-256으로 해싱합니다."""
    return hashlib.sha256(token.encode()).hexdigest()

def verify_token_hash(token: str, hashed_token: str) -> bool:
    """입력된 토큰과 해싱된 토큰이 일치하는지 확인합니다."""
    return hash_token(token) == hashed_token
