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
