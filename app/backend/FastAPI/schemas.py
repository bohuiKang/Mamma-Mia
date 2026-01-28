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

class CCTVBase(BaseModel):
    cctv_id: str
    name: str
    location_name: Optional[str] = None
    stream_url: Optional[str] = None
    x_pos: Optional[float] = None
    y_pos: Optional[float] = None
    is_active: bool = True
    status: str = "offline"

class CCTVCreate(CCTVBase):
    pass

class CCTVUpdate(BaseModel):
    name: Optional[str] = None
    location_name: Optional[str] = None
    stream_url: Optional[str] = None
    x_pos: Optional[float] = None
    y_pos: Optional[float] = None
    is_active: Optional[bool] = None
    status: Optional[str] = None

class CCTVRead(CCTVBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

class SearchRequest(BaseModel):
    raw_text: str
    start_time: str
    end_time: Optional[str] = None
    cctv_ids: List[str]

class SearchHistoryRead(BaseModel):
    id: int
    search_id: str
    prompt: Optional[str]
    filters: Optional[str]
    status: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

