from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import Column
from sqlalchemy.dialects.mysql import JSON

class User(SQLModel, table=True):
    __tablename__ = "users"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    roles: str  # Comma separated roles like "admin,operator"
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.now)

class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_logs"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id")
    user_name: Optional[str] = None
    role: Optional[str] = None
    action: str
    action_type: str  # LOGIN, SEARCH, VIEW, etc.
    resource: Optional[str] = None
    resource_id: Optional[str] = None
    status: str
    details: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)

class CCTV(SQLModel, table=True):
    __tablename__ = "cameras"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    cctv_id: str = Field(index=True, unique=True) # Logical ID like "C-001"
    name: str # Descriptive name "North Gate Camera"
    location_name: Optional[str] = None # "Building A Entrance"
    stream_url: Optional[str] = None # RTSP/HTTP stream URL
    
    # Position on the map image (percentage 0-100)
    x_pos: Optional[float] = Field(default=None)
    y_pos: Optional[float] = Field(default=None)
    
    is_active: bool = Field(default=True)
    status: str = Field(default="offline") # 'online', 'offline', 'maintenance'
    
    created_at: datetime = Field(default_factory=datetime.now)

class SearchSession(SQLModel, table=True):
    __tablename__ = "search_sessions"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    search_id: str = Field(index=True, unique=True)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id")
    prompt: Optional[str] = None
    filters: Optional[str] = None # Use string to store JSON for simplicity
    status: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)

class Candidate(SQLModel, table=True):
    __tablename__ = "candidates"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: str = Field(index=True)
    camera_id: str = Field(index=True) # References CCTV.cctv_id
    score: float
    timestamp: datetime
    meta: Optional[str] = None # JSON string
    search_session_id: Optional[int] = Field(default=None, foreign_key="search_sessions.id")

class Media(SQLModel, table=True):
    __tablename__ = "media"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    object_id: int = Field(index=True)
    object_type: str = Field(index=True) # 'CANDIDATE', 'CCTV', etc.
    url: str
    storage_path: Optional[str] = None
    mime: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.now)

class Favorite(SQLModel, table=True):
    __tablename__ = "favorites"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    candidate_id: int = Field(foreign_key="candidates.id")
    created_at: datetime = Field(default_factory=datetime.now)