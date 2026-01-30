from datetime import datetime, timedelta, timezone
from typing import Optional, List, Any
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
    roles: Optional[str] = Field(default="operator") # e.g. "admin,operator"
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
    cctvs: Optional[Any] = Field(default=None, sa_column=Column(sa.JSON)) # JSON list of cctv_ids
    search_start_time: Optional[datetime] = Field(default=None)
    search_end_time: Optional[datetime] = Field(default=None)
    status: str = Field(default="completed")
    created_at: datetime = Field(default_factory=get_current_time)

    user: Optional[User] = Relationship(back_populates="sessions")
    candidates: List["Candidate"] = Relationship(back_populates="search_session")
    realtime_candidates: List["RealtimeCandidate"] = Relationship(back_populates="search_session")

class CCTV(SQLModel, table=True):
    __tablename__ = "cctvs"
    id: Optional[int] = Field(default=None, primary_key=True)
    cctv_id: str = Field(unique=True, index=True) 
    label: Optional[str] = Field(default=None)       
    location: Optional[str] = Field(default=None)    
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

# New models for Candidates
class Candidate(SQLModel, table=True):
    __tablename__ = "candidates"
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_uuid: str = Field(unique=True, index=True)
    search_session_id: Optional[int] = Field(default=None, foreign_key="search_sessions.id")
    cctv_id: Optional[str] = Field(default=None, foreign_key="cctvs.cctv_id", index=True) 
    seen_at: Optional[datetime] = Field(default=None, index=True)
    top_score: Optional[float] = Field(default=None)
    created_at: datetime = Field(default_factory=get_current_time)

    search_session: Optional[SearchSession] = Relationship(back_populates="candidates")
    cctv: Optional["CCTV"] = Relationship()
    images: List["CandidateImage"] = Relationship(back_populates="candidate")
    clips: List["CandidateClip"] = Relationship(back_populates="candidate")

class CandidateImage(SQLModel, table=True):
    __tablename__ = "candidate_images"
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: Optional[int] = Field(default=None, foreign_key="candidates.id")
    realtime_candidate_id: Optional[int] = Field(default=None, foreign_key="realtime_candidates.id")
    person_uid: Optional[str] = Field(default=None, index=True)
    image_path: str
    similarity_score: Optional[float] = Field(default=None)
    created_at: datetime = Field(default_factory=get_current_time)

    candidate: Optional[Candidate] = Relationship(back_populates="images")
    realtime_candidate: Optional["RealtimeCandidate"] = Relationship(back_populates="images")
    thumbnail_for_clips: List["CandidateClip"] = Relationship(back_populates="thumbnail_image")

class CandidateClip(SQLModel, table=True):
    __tablename__ = "candidate_clips"
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: int = Field(foreign_key="candidates.id")
    clip_path: str
    clip_start_time: Optional[datetime] = Field(default=None)
    clip_end_time: Optional[datetime] = Field(default=None)
    duration_sec: Optional[float] = Field(default=None)
    thumbnail_image_id: Optional[int] = Field(default=None, foreign_key="candidate_images.id")
    created_at: datetime = Field(default_factory=get_current_time)

    candidate: Candidate = Relationship(back_populates="clips")
    thumbnail_image: Optional[CandidateImage] = Relationship(back_populates="thumbnail_for_clips")

class RealtimeCandidate(SQLModel, table=True):
    __tablename__ = "realtime_candidates"
    id: Optional[int] = Field(default=None, primary_key=True)
    instance_id: str = Field(unique=True, index=True)
    search_session_id: Optional[int] = Field(
        default=None, 
        sa_column=sa.Column(sa.Integer, sa.ForeignKey("search_sessions.id", ondelete="CASCADE"))
    )
    cctv_id: Optional[str] = Field(default=None, index=True)
    seen_at: Optional[datetime] = Field(default=None, index=True)
    top_score: Optional[float] = Field(default=None)
    created_at: datetime = Field(default_factory=get_current_time)

    search_session: Optional[SearchSession] = Relationship(back_populates="realtime_candidates")
    images: List[CandidateImage] = Relationship(back_populates="realtime_candidate")
