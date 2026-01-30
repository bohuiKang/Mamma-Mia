from pydantic import BaseModel, model_validator, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime

# --- CCTV Schemas ---
class CCTVBase(BaseModel):
    cctv_id: str
    name: Optional[str] = Field(default=None, alias="label")
    location_name: Optional[str] = Field(default=None, alias="location")
    stream_url: Optional[str] = Field(default=None, alias="rtsp_url")
    is_active: bool = True
    x_pos: float = 0.0
    y_pos: float = 0.0

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

class CCTVCreate(CCTVBase):
    pass

class CCTVUpdate(BaseModel):
    name: Optional[str] = Field(default=None, alias="label")
    location_name: Optional[str] = Field(default=None, alias="location")
    stream_url: Optional[str] = Field(default=None, alias="rtsp_url")
    is_active: Optional[bool] = None
    x_pos: Optional[float] = None
    y_pos: Optional[float] = None

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

class CCTVRead(BaseModel):
    id: int
    cctv_id: str
    name: Optional[str] = None
    location_name: Optional[str] = None
    stream_url: Optional[str] = None
    is_active: bool
    status: str = "online" 
    x_pos: float
    y_pos: float

    @model_validator(mode="before")
    @classmethod
    def from_model(cls, data):
        if hasattr(data, "label") or (isinstance(data, dict) and "label" in data):
            label = getattr(data, "label", None) if hasattr(data, "label") else data.get("label")
            location = getattr(data, "location", None) if hasattr(data, "location") else data.get("location")
            rtsp_url = getattr(data, "rtsp_url", None) if hasattr(data, "rtsp_url") else data.get("rtsp_url")
            is_active = getattr(data, "is_active", True) if hasattr(data, "is_active") else data.get("is_active", True)
            x_pos = getattr(data, "x_pos", 0.0) if hasattr(data, "x_pos") else data.get("x_pos", 0.0)
            y_pos = getattr(data, "y_pos", 0.0) if hasattr(data, "y_pos") else data.get("y_pos", 0.0)
            
            return {
                "id": getattr(data, "id", None) if hasattr(data, "id") else data.get("id"),
                "cctv_id": getattr(data, "cctv_id", None) if hasattr(data, "cctv_id") else data.get("cctv_id"),
                "name": label,
                "location_name": location,
                "stream_url": rtsp_url,
                "is_active": is_active,
                "status": "online" if is_active else "offline",
                "x_pos": float(x_pos) if x_pos is not None else 0.0,
                "y_pos": float(y_pos) if y_pos is not None else 0.0
            }
        return data

    model_config = ConfigDict(from_attributes=True)

# --- Audit Log Schemas ---
class AuditLogRead(BaseModel):
    id: int
    user_id: Optional[int]
    user_name: Optional[str]
    action_type: str
    resource: str
    resource_id: Optional[str]
    details: Optional[str]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Search Session Schemas ---
class SearchCreate(BaseModel):
    raw_text: Optional[str] = None
    prompt: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    cctv_ids: Optional[List[str]] = None
    cctvs: Optional[List[str]] = None

class SearchTimeRange(BaseModel):
    start_time: str
    end_time: str

class SearchStartParams(BaseModel):
    raw_text: str
    time_range: SearchTimeRange
    cctv_ids: List[str]

class SearchStartRequest(BaseModel):
    search_id: str
    search_params: SearchStartParams

class SearchSessionRead(BaseModel):
    id: int
    search_id: str
    user_id: Optional[int]
    prompt: Optional[str]
    cctvs: Optional[List[str]]
    search_start_time: Optional[datetime]
    search_end_time: Optional[datetime]
    status: str
    created_at: datetime
    filters: Optional[dict] = None
    model_config = ConfigDict(from_attributes=True)

# --- Candidate Schemas ---
class CandidateImageRead(BaseModel):
    id: int
    candidate_id: Optional[int] = None
    realtime_candidate_id: Optional[int] = None
    person_uid: Optional[str] = None
    image_path: str
    similarity_score: Optional[float] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class CandidateClipRead(BaseModel):
    id: int
    clip_path: str
    clip_start_time: Optional[datetime]
    clip_end_time: Optional[datetime]
    duration_sec: Optional[float]
    thumbnail_image_id: Optional[int]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class CandidateRead(BaseModel):
    id: int
    candidate_uuid: str
    search_session_id: Optional[int]
    cctv_id: Optional[str]
    seen_at: Optional[datetime]
    top_score: Optional[float]
    created_at: datetime
    images: List[CandidateImageRead] = []
    clips: List[CandidateClipRead] = []
    cctv: Optional[CCTVRead] = None

    model_config = ConfigDict(from_attributes=True)

# --- Realtime Candidate Schemas ---
class RealtimeCandidateRead(BaseModel):
    id: int
    instance_id: str
    search_session_id: Optional[int]
    cctv_id: Optional[str]
    seen_at: Optional[datetime]
    top_score: Optional[float]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# --- AI Callback Schemas ---
class AICallbackRequest(BaseModel):
    priority: int
    timestamp: datetime
    search_id: str
    cctv_id: str
    person_uid: Optional[str] = None
    event_uid: str
    top_score: float

# --- User Schemas ---
class UserBase(BaseModel):
    username: str
    roles: List[str]
    is_active: bool = True

    model_config = ConfigDict(from_attributes=True)

class UserCreate(UserBase):
    password: Optional[str] = None

class UserUpdate(BaseModel):
    roles: Optional[List[str]] = None
    is_active: Optional[bool] = None

class UserRead(BaseModel):
    id: int
    username: str
    roles: List[str]
    status: str
    is_active: bool
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def transform_user(cls, data):
        # Allow passing through if it's already a valid dict with roles as a list
        if isinstance(data, dict) and isinstance(data.get("roles"), list):
            return data

        # Extract values from either an object or a dict
        is_active = getattr(data, "is_active", True) if hasattr(data, "is_active") else data.get("is_active", True)
        roles_raw = getattr(data, "roles", "") if hasattr(data, "roles") else data.get("roles", "")
        
        # Handle cases where roles might be None
        if roles_raw is None:
            roles_raw = ""

        # Convert roles string to list if necessary
        if isinstance(roles_raw, str):
            roles_list = [r.strip() for r in roles_raw.split(",") if r.strip()]
        else:
            roles_list = roles_raw if isinstance(roles_raw, list) else []

        # Build the final dict
        data_dict = {
            "id": getattr(data, "id") if hasattr(data, "id") else data.get("id"),
            "username": getattr(data, "username") if hasattr(data, "username") else data.get("username"),
            "roles": roles_list,
            "status": "active" if is_active else "inactive",
            "is_active": is_active,
            "created_at": getattr(data, "created_at") if hasattr(data, "created_at") else data.get("created_at")
        }
        return data_dict

    model_config = ConfigDict(from_attributes=True)

# For Admin Dashboard
class AdminUserRead(UserRead):
    pass

class AdminUserCreate(UserCreate):
    pass

class AdminUserUpdate(BaseModel):
    roles: Optional[List[str]] = None
    status: Optional[str] = None # "active" | "inactive"

# --- Token Schemas ---
class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserRead

class PasswordResetResponse(BaseModel):
    new_password: str

class LoginRequest(BaseModel):
    username: str
    password: str

class UserReadList(BaseModel):
    items: List[UserRead]
    total: int
