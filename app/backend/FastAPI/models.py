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

class SearchSession(SQLModel, table=True):
    __tablename__ = "search_sessions"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    search_id: str = Field(index=True, unique=True) # Added
    user_id: Optional[int] = Field(default=None, foreign_key="users.id")
    prompt: str # Renamed from raw_text
    filters: dict = Field(default_factory=dict, sa_column=Column(JSON)) # Added
    status: str = Field(default="PENDING") # Added
    created_at: datetime = Field(default_factory=datetime.now)

