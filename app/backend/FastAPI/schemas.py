from pydantic import BaseModel, model_validator, Field
from typing import Optional, List
from datetime import datetime

# CCTV Schemas
class CameraBase(BaseModel):
    # Frontend names
    cctv_id: str = Field(alias="cctv_id")
    name: Optional[str] = Field(default=None, alias="name")
    location_name: Optional[str] = Field(default=None, alias="location_name")
    stream_url: Optional[str] = Field(default=None, alias="stream_url")
    is_active: bool = True
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    x_pos: float = 0.0
    y_pos: float = 0.0

    class Config:
        populate_by_name = True

class CameraCreate(CameraBase):
    pass

class CameraUpdate(BaseModel):
    name: Optional[str] = None
    location_name: Optional[str] = None
    stream_url: Optional[str] = None
    is_active: Optional[bool] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    x_pos: Optional[float] = None
    y_pos: Optional[float] = None

class CameraRead(BaseModel):
    id: int
    cctv_id: str
    name: Optional[str] = None
    location_name: Optional[str] = None
    stream_url: Optional[str] = None
    is_active: bool
    status: str = "online" 
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    x_pos: float
    y_pos: float

    @model_validator(mode="before")
    @classmethod
    def from_model(cls, data):
        if hasattr(data, "camera_id"): # From DB model
            return {
                "id": data.id,
                "cctv_id": data.camera_id,
                "name": data.label,
                "location_name": data.location,
                "stream_url": data.rtsp_url,
                "is_active": data.is_active,
                "status": "online" if data.is_active else "offline",
                "latitude": data.latitude,
                "longitude": data.longitude,
                "x_pos": data.x_pos or 0.0,
                "y_pos": data.y_pos or 0.0
            }
        return data

    class Config:
        from_attributes = True

# Audit Log Schemas
class AuditLogRead(BaseModel):
    id: int
    user_id: Optional[int]
    user_name: Optional[str]
    action_type: str
    resource: str
    resource_id: Optional[str]
    details: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

# Search Session Schemas
class SearchCreate(BaseModel):
    raw_text: Optional[str] = None
    prompt: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    cctv_ids: Optional[List[str]] = None
    cameras: Optional[List[str]] = None

class SearchSessionRead(BaseModel):
    id: int
    search_id: str
    user_id: Optional[int]
    prompt: Optional[str]
    cameras: Optional[List[str]]
    search_start_time: Optional[datetime]
    search_end_time: Optional[datetime]
    status: str
    created_at: datetime
    filters: Optional[dict] = None

    class Config:
        from_attributes = True

# User Schemas
class UserBase(BaseModel):
    username: str
    roles: List[str]
    is_active: bool = True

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
        if hasattr(data, "is_active") or (isinstance(data, dict) and "is_active" in data):
            is_active = getattr(data, "is_active", True) if hasattr(data, "is_active") else data.get("is_active", True)
            roles = getattr(data, "roles", []) if hasattr(data, "roles") else data.get("roles", [])
            data_dict = data.__dict__.copy() if hasattr(data, "__dict__") else data.copy()
            if isinstance(roles, str):
                data_dict["roles"] = [r.strip() for r in roles.split(",") if r.strip()]
            data_dict["status"] = "active" if is_active else "inactive"
            return data_dict
        return data

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserRead

class PasswordResetResponse(BaseModel):
    new_password: str

class UserReadList(BaseModel):
    items: List[UserRead]
    total: int

