from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.v1.endpoints import auth, audit, admin, cctv, search
from database import init_db

app = FastAPI(title="MIA-SEARCH API", version="1.0.0")

# CORS Settings
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    init_db()

# Include Routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["audit"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
app.include_router(cctv.router, prefix="/api/v1/cctv", tags=["cctv"])
app.include_router(search.router, prefix="/api/v1/search", tags=["search"])

@app.get("/")
def read_root():
    return {"message": "Welcome to MIA-SEARCH API"}
