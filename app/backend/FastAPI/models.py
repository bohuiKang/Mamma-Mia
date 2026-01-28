from datetime import datetime, timedelta, timezone
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship, Column
import sqlalchemy as sa

# Helper to get current time in KST (UTC+9)
def get_current_time():
    return datetime.now(timezone(timedelta(hours=9)))

class User(SQLModel, table=True):
    __tablename__ = "users"
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str
    roles: str = Field(default="operator") # e.g. "admin,operator"
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=get_current_time)

    sessions: List["SearchSession"] = Relationship(back_populates="user")
    audit_logs: List["AuditLog"] = Relationship(back_populates="user")

class SearchSession(SQLModel, table=True):
    __tablename__ = "search_sessions"
    id: Optional[int] = Field(default=None, primary_key=True)
    search_id: str = Field(unique=True, index=True)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id")
    prompt: Optional[str] = Field(default=None, sa_column=Column(sa.Text))
    cameras: Optional[List[str]] = Field(default=None, sa_column=Column(sa.JSON))
    search_start_time: Optional[datetime] = Field(default=None)
    search_end_time: Optional[datetime] = Field(default=None)
    status: str = Field(default="completed")
    created_at: datetime = Field(default_factory=get_current_time)

    user: Optional[User] = Relationship(back_populates="sessions")

class Camera(SQLModel, table=True):
    __tablename__ = "cameras"
    id: Optional[int] = Field(default=None, primary_key=True)
    camera_id: str = Field(unique=True, index=True) 
    label: Optional[str] = Field(default=None)       
    location: Optional[str] = Field(default=None)    
    latitude: Optional[float] = Field(default=None)
    longitude: Optional[float] = Field(default=None)
    x_pos: Optional[float] = Field(default=0.0)
    y_pos: Optional[float] = Field(default=0.0)
    rtsp_url: Optional[str] = Field(default=None, sa_column=Column(sa.Text))
    is_active: bool = Field(default=True)

class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_logs"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id")
    user_name: Optional[str] = Field(default=None)
    action_type: str 
    resource: str 
    resource_id: Optional[str] = Field(default=None)
    details: Optional[str] = Field(default=None, sa_column=Column(sa.Text))
    created_at: datetime = Field(default_factory=get_current_time)

    user: Optional[User] = Relationship(back_populates="audit_logs")

