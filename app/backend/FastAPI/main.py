import os
import mimetypes
from fastapi import FastAPI

# MIME 타입 초기화 (Windows 등에서 mp4 등이 누락되는 경우 방지)
mimetypes.init()
mimetypes.add_type('video/mp4', '.mp4')
mimetypes.add_type('video/quicktime', '.mov')
from fastapi.middleware.cors import CORSMiddleware

from api.v1.endpoints import auth, audit, admin, cctv, search
from database import init_db

app = FastAPI(title="MAMMA-MIA API", version="1.0.0")

# 환경/원본 처리
ENV = os.getenv("ENV", "development").strip().lower()   # "production"일 때 더 엄격하게
raw = os.getenv("ALLOWED_ORIGINS", "").strip()
allowed_origins = [o.strip() for o in raw.split(",") if o.strip()]

# 개발 편의를 위한 기본값 (ENV 가 development 일 때만 fallback 허용)
if ENV == "development" and not allowed_origins:
    allowed_origins = ["http://localhost:3000"]

# 운영 환경 검증: production에서는 반드시 명시적 origin을 요구
if ENV == "production":
    if not allowed_origins:
        raise RuntimeError("ALLOWED_ORIGINS must be set in production (comma-separated list of exact origins).")
    if "*" in allowed_origins:
        raise RuntimeError("Do NOT use '*' in ALLOWED_ORIGINS in production when allow_credentials is true.")

# 안전한 CORS 설정 (허용할 메서드/헤더는 최소한으로)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins else ["*"],  # dev fallback
    allow_credentials=True,  # 필요시 True. production이면 allowed_origins에 구체 도메인이 있어야 함.
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With", "Range"],
    expose_headers=["Content-Range", "Accept-Ranges"],
)

@app.on_event("startup")
def on_startup():
    init_db()

# routers...
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["audit"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
app.include_router(cctv.router, prefix="/api/v1/cctv", tags=["cctv"])
app.include_router(search.router, prefix="/api/v1/search", tags=["search"])

from fastapi.staticfiles import StaticFiles
# Serve static files (images, clips) from the storage directory
app.mount("/storage", StaticFiles(directory="storage"), name="storage")

@app.get("/")
def read_root():
    return {"message": "Welcome to MIA-SEARCH API"}
