from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class UserBase(BaseModel):
    username: str
    roles: str

class UserCreate(UserBase):
    password: str

class UserRead(UserBase):
    id: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class AdminUserRead(BaseModel):
    id: int
    username: str
    roles: List[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

class AdminUserCreate(BaseModel):
    username: str
    password: Optional[str] = None
    roles: List[str]

class AdminUserUpdate(BaseModel):
    status: Optional[str] = None
    roles: Optional[List[str]] = None

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserRead

class LoginRequest(BaseModel):
    username: str
    password: str

class AuditLogCreate(BaseModel):
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    role: Optional[str] = None
    action: str
    action_type: str
    resource: Optional[str] = None
    resource_id: Optional[str] = None
    status: str
    details: Optional[str] = None

# Search Related Schemas
class SearchRequest(BaseModel):
    raw_text: str
    start_time: datetime
    end_time: Optional[datetime] = None  # None indicates "Real-time" search
    cctv_ids: List[str]

class SearchPayload(BaseModel):
    index: int
    raw_text: str
    start_time: datetime
    end_time: Optional[datetime] = None
    cctv_ids: List[str]

class SearchResultItem(BaseModel):
    id: str
    terminal_id: str
    timestamp: datetime
    image_url: Optional[str] = None
    score: float
    metadata: Optional[dict] = None

class SearchResponse(BaseModel):
    payload: SearchPayload
    results: List[SearchResultItem]
    total_count: int
    execution_time_ms: float
