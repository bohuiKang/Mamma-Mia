from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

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
