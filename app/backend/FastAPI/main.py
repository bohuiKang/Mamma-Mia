import os
import mimetypes
from fastapi import FastAPI

# MIME 타입 초기화 (Windows 등에서 mp4 등이 누락되는 경우 방지)
mimetypes.init()
mimetypes.add_type('video/mp4', '.mp4')
mimetypes.add_type('video/quicktime', '.mov')
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# MIME 타입 초기화 (Windows 등에서 mp4 등이 누락되는 경우 방지)
# 브라우저에서 비디오 파일을 올바르게 스트리밍하기 위해 필수적입니다.
mimetypes.init()
mimetypes.add_type('video/mp4', '.mp4')
mimetypes.add_type('video/quicktime', '.mov')

# 엔드포인트 및 DB 초기화 모듈 임포트
from api.v1.endpoints import auth, audit, admin, cctv, search
from database import init_db

# FastAPI 애플리케이션 정의
app = FastAPI(
    title="MAMMA-MIA API", 
    description="MIA-SEARCH 시스템의 백엔드 서버",
    version="1.0.0"
)

# --- 환경 설정 및 CORS 처리 ---
# ENV: 운영("production") 또는 개발("development") 모드 구분
ENV = os.getenv("ENV", "development").strip().lower()

# ALLOWED_ORIGINS: CORS 허용 도메인 목록 (콤마로 구분된 문자열)
raw = os.getenv("ALLOWED_ORIGINS", "").strip()
allowed_origins = [o.strip() for o in raw.split(",") if o.strip()]

# 개발 환경 편의를 위한 기본값 설정
if ENV == "development" and not allowed_origins:
    allowed_origins = ["http://localhost:3000"]

# 운영 환경 보안 검증: 배포 시에는 반드시 명시적인 Origin 설정이 필요함
if ENV == "production":
    if not allowed_origins:
        # 운영 환경에서 도메인 설정이 누락되면 서버 실행을 차단하여 보안 사고 예방
        raise RuntimeError("ALLOWED_ORIGINS must be set in production.")
    if "*" in allowed_origins:
        # 자격 증명(Credentials)을 허용할 때는 와일드카드(*) 사용 불가
        raise RuntimeError("Do NOT use '*' in ALLOWED_ORIGINS in production when allow_credentials is true.")

# CORS 미들웨어 추가 (프론트엔드-백엔드 간 통신 허용)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins else ["*"],
    allow_credentials=True, # 쿠키 및 인증 헤더 전송 허용
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With", "Range"],
    expose_headers=["Content-Range", "Accept-Ranges"], # 비디오 스트리밍 처리를 위한 헤더 노출
)

@app.on_event("startup")
def on_startup():
    """서버 시작 시 데이터베이스를 초기화하고 필요한 익스텐션을 설치합니다."""
    init_db()

# --- 라우터 등록 (기능별 엔드포인트 분리) ---
app.include_router(auth.router, prefix="/api/v1/auth", tags=["사용자 인증"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["감사 로그"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["관리자 도구"])
app.include_router(cctv.router, prefix="/api/v1/cctv", tags=["CCTV 관리"])
app.include_router(search.router, prefix="/api/v1/search", tags=["탐색 및 분석"])

# --- 정적 파일 서버 설정 ---
# 업로드된 이미지와 영상 클립을 프론트엔드에서 접근할 수 있도록 /storage 경로로 서빙
# 이 경로는 엔진엑스(Nginx) 설정 시에도 동일하게 맞춰주는 것이 좋습니다.
storage_dir = os.path.join(os.getcwd(), "storage")
if not os.path.exists(storage_dir):
    os.makedirs(storage_dir)
app.mount("/storage", StaticFiles(directory=storage_dir), name="storage")

@app.get("/", tags=["기본"])
def read_root():
    """API 서버 상태 확인을 위한 루트 엔드포인트"""
    return {"message": "Welcome to MIA-SEARCH API", "status": "running", "env": ENV}

