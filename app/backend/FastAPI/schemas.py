from pydantic import BaseModel, model_validator, Field, ConfigDict, computed_field
from typing import Optional, List, Dict, Any
from datetime import datetime

# --- CCTV 관련 스키마 ---

class CCTVCreate(BaseModel):
    """CCTV 신규 등록 시 사용하는 요청 스키마"""
    cctv_id: str
    label: str
    location: Optional[str] = None
    cctv_url: Optional[str] = None
    is_active: bool = True
    x_pos: float = 0.0
    y_pos: float = 0.0

class CCTVUpdate(BaseModel):
    """CCTV 정보 수정 시 사용하는 요청 스키마 (Partial Update 지원)"""
    label: Optional[str] = None
    location: Optional[str] = None
    cctv_url: Optional[str] = None
    is_active: Optional[bool] = None
    x_pos: Optional[float] = None
    y_pos: Optional[float] = None

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

class CCTVRead(BaseModel):
    """CCTV 정보 조회 시 사용하는 응답 스키마"""
    id: int
    cctv_id: str
    label: Optional[str] = None
    location: Optional[str] = None
    cctv_url: Optional[str] = None
    is_active: bool
    status: str = "online" 
    x_pos: float
    y_pos: float

    @model_validator(mode="before")
    @classmethod
    def from_model(cls, data):
        """DB 모델의 필드명을 API 스펙에 맞게 변환하는 벨리데이터"""
        # [통일] CCTV 모델 인스턴스 또는 딕셔너리로부터 필드 추출
        if hasattr(data, "cctv_id") or (isinstance(data, dict) and "cctv_id" in data):
            # [수정]getattr로 값을 가져오되, 만약 값이 None이면 기본값을 사용하도록 보완
            _id = getattr(data, "id", None) if hasattr(data, "id") else data.get("id")
            _cctv_id = getattr(data, "cctv_id", None) if hasattr(data, "cctv_id") else data.get("cctv_id")
            _label = getattr(data, "label", None) if hasattr(data, "label") else data.get("label")
            _location = getattr(data, "location", None) if hasattr(data, "location") else data.get("location")
            # 폴백: location (DB) -> location (Schema)
            if _location is None and isinstance(data, dict):
                _location = data.get("location_name")
            
            _is_active = getattr(data, "is_active", True) if hasattr(data, "is_active") else data.get("is_active", True)
            if _is_active is None: _is_active = True
            
            _x = getattr(data, "x_pos", 0.0) if hasattr(data, "x_pos") else data.get("x_pos", 0.0)
            _y = getattr(data, "y_pos", 0.0) if hasattr(data, "y_pos") else data.get("y_pos", 0.0)
            _url = getattr(data, "cctv_url", None) if hasattr(data, "cctv_url") else data.get("cctv_url")
            
            return {
                "id": _id if _id is not None else 0,
                "cctv_id": _cctv_id if _cctv_id is not None else "UNKNOWN",
                "label": _label if _label is not None else "", 
                "location": _location if _location is not None else "",
                "cctv_url": _url,
                "is_active": _is_active,
                "status": "online" if _is_active else "offline",
                "x_pos": float(_x) if _x is not None else 0.0,
                "y_pos": float(_y) if _y is not None else 0.0
            }
        return data

    model_config = ConfigDict(from_attributes=True)

# --- 감사 로그 관련 스키마 ---
class AuditLogRead(BaseModel):
    """시스템 활동 로그 조회 시 사용하는 응답 스키마"""
    id: int
    user_id: Optional[int]
    user_name: Optional[str]
    action_type: str
    resource: str
    resource_id: Optional[str]
    details: Optional[str]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- 탐색 세션 관련 스키마 ---
class SearchCreate(BaseModel):
    """새로운 탐색 세션 생성 시 사용하는 요청 스키마"""
    raw_text: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    cctv_ids: Optional[List[str]] = None

class SearchTimeRange(BaseModel):
    """탐색 시간 범위를 정의하는 스키마"""
    search_start_time: str
    search_end_time: str

class SearchStartParams(BaseModel):
    """탐색 시작에 필요한 상세 파라미터"""
    raw_text: str
    request_time: str # 백엔드 요청 시점 (ISO 8601)
    time_range: SearchTimeRange
    cctv_ids: List[str]
    extra_metadata: Optional[Dict[str, Any]] = Field(default=None, validation_alias="metadata", serialization_alias="metadata") # [추가]
    
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

class SearchStartRequest(BaseModel):
    """AI 엔진에 탐색 시작을 요청하는 최상위 스키마"""
    search_id: str
    search_params: SearchStartParams

class SearchSessionRead(BaseModel):
    """탐색 세션 정보 조회 시 사용하는 응답 스키마"""
    id: int
    search_id: str
    user_id: Optional[int]
    raw_text: Optional[str]
    cctvs: Optional[List[str]]
    search_start_time: Optional[datetime]
    search_end_time: Optional[datetime]
    status: Optional[str] = "created"
    completed_cctvs: Optional[List[str]] = None
    extra_metadata: Optional[Any] = Field(None, serialization_alias="metadata") # [추가]
    auth_token: Optional[str] = None # Edge/Main AI 인증용 키
    created_at: datetime
    filters: Optional[dict] = None
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

# --- 후보군(객체 발견) 관련 스키마 ---
class CandidateImageRead(BaseModel):
    """발견된 후보 객체의 이미지 정보 조회 스키마"""
    id: int
    candidate_id: Optional[int] = None
    realtime_candidate_id: Optional[int] = None
    web_image_path: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class CandidateClipRead(BaseModel):
    """발견된 후보 객체의 영상 클립 정보 조회 스키마"""
    id: int
    web_clip_path: str
    clip_start_time: Optional[datetime]
    clip_end_time: Optional[datetime]
    duration_sec: Optional[float]
    thumbnail_image_id: Optional[int]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class CandidateRead(BaseModel):
    """발견된 후보(객체) 전체 정보를 조회하는 응답 스키마"""
    id: int
    event_uid: str
    search_session_id: Optional[int]
    cctv_db_id: Optional[int] # 내부 DB ID
    siglip_score: Optional[float]
    edge_score: Optional[float] # [추가] 엣지 점수
    created_at: datetime
    images: List[CandidateImageRead] = []
    clips: List[CandidateClipRead] = []
    cctv: Optional[CCTVRead] = None
    extra_metadata: Optional[Any] = Field(None, serialization_alias="metadata") # [추가]
    
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @computed_field
    @property
    def seen_at(self) -> Optional[datetime]:
        """기존 필드와의 호환성을 위해 created_at을 seen_at으로 반환"""
        return self.created_at

    @computed_field
    @property
    def cctv_id(self) -> Optional[str]:
        """관계된 CCTV 객체에서 문자열 ID 추출"""
        return self.cctv.cctv_id if self.cctv else None

    @computed_field
    @property
    def label(self) -> Optional[str]:
        """프론트엔드에서 사용하는 카메라 이름 필드"""
        return self.cctv.label if self.cctv else None

# --- Edge 콜백 메타데이터 스키마 ---
class EdgeMetadata(BaseModel):
    """
    Edge 장치가 발견된 객체(Raw Data)를 백엔드로 업로드할 때 
    metadata 필드(JSON)에 담아 보낼 정보들을 정의합니다.
    """
    search_id: str          # 탐색 세션 ID
    cctv_id: str            # CCTV 관리 ID (CAM01 등)
    event_uid: str          # 이벤트 고유 ID (파일명으로 사용)
    clip_start_time: datetime  # 영상 클립 시작 시각
    clip_end_time: datetime    # 영상 클립 종료 시각

# --- 실시간 후보군 스키마 ---
class RealtimeCandidateRead(BaseModel):
    """실시간으로 발견된 후보 정보 조회 응답 스키마"""
    id: int
    event_uid: str
    search_session_id: Optional[int]
    cctv_db_id: Optional[int]
    edge_score: Optional[float] # [추가] 엣지 점수
    extra_metadata: Optional[Any] = Field(None, serialization_alias="metadata") # [추가]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

# --- AI 콜백 요청 스키마 ---
class AICallbackRequest(BaseModel):
    """
    AI 엔진이 분석 중 발견한 후보군(객체) 정보를 백엔드로 전송할 때 사용하는 스키마입니다.
    이미지 및 영상 파일과 함께 전송되는 메타데이터를 정의합니다.
    """
    priority: int           # 우선순위 (1: 실시간 탐지, 2: 과거 데이터 분석)
    search_id: str          # 해당 탐색 작업을 식별하는 고유 ID (UUID)
    cctv_id: str            # 객체가 발견된 CCTV의 관리 ID (예: CAM01)
    event_uid: str          # 발견된 이벤트의 고유 ID (파일명으로 사용됨)
    siglip_score: float     # AI 모델이 계산한 유사도 점수 (0.0 ~ 1.0)
    edge_score: Optional[float] = None # [추가] 엣지에서 계산한 점수
    embedding: Optional[List[float]] = None    # [추가] pgvector 저장을 위한 벡터값 (512차원)
    duration_sec: Optional[float] = None    # 발견 전후 영상 클립의 길이 (초 단위)
    clip_start_time: Optional[datetime] = None # 클립 시작 시각 (ISO8601)
    clip_end_time: Optional[datetime] = None   # 클립 종료 시각 (ISO8601)
    metadata: Optional[Dict[str, Any]] = None # [추가] AI가 보낸 추가 메타데이터

class SearchCompleteRequest(BaseModel):
    """
    메인 AI 엔진이 특정 탐색 세션의 모든 분석을 마쳤음을 알릴 때 사용하는 스키마입니다.
    프론트엔드에 탐색 종료 및 자동 정렬 시점을 알리는 트리거로 사용됩니다.
    """
    search_id: str          # 종료된 탐색 작업의 고유 ID
    cctv_id: str            # 탐색을 마친 CCTV의 ID

class SearchCompleteWrapper(BaseModel):
    """AI 엔진이 보내는 'data' 래퍼를 처리하기 위한 스키마"""
    data: SearchCompleteRequest

# --- 사용자 및 토큰 관련 스키마 ---
class UserRead(BaseModel):
    """사용자 정보 조회 시 사용하는 응답 스키마"""
    id: int
    username: str
    roles: List[str]
    status: str
    is_active: bool
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def transform_user(cls, data):
        """DB 모델의 roles(스트링)을 리스트로 변환하고 상태값을 설정하는 벨리데이터"""
        if isinstance(data, dict) and isinstance(data.get("roles"), list):
            return data
        is_active = getattr(data, "is_active", True) if hasattr(data, "is_active") else data.get("is_active", True)
        roles_raw = getattr(data, "roles", "") if hasattr(data, "roles") else data.get("roles", "")
        if roles_raw is None: roles_raw = ""
        if isinstance(roles_raw, str):
            roles_list = [r.strip() for r in roles_raw.split(",") if r.strip()]
        else:
            roles_list = roles_raw if isinstance(roles_raw, list) else []
        return {
            "id": getattr(data, "id", None) if hasattr(data, "id") else data.get("id"),
            "username": getattr(data, "username", "") if hasattr(data, "username") else data.get("username", ""),
            "roles": roles_list,
            "status": "active" if is_active else "inactive",
            "is_active": is_active,
            "created_at": getattr(data, "created_at", None) if hasattr(data, "created_at") else data.get("created_at")
        }
    model_config = ConfigDict(from_attributes=True)

class UserCreate(BaseModel):
    """사용자 계정 생성 시 사용하는 요청 스키마"""
    username: str
    password: str
    roles: List[str] = ["operator"]

class Token(BaseModel):
    """JWT 토큰 응답 스키마"""
    access_token: str
    token_type: str
    user: UserRead

class LoginRequest(BaseModel):
    """로그인 요청 스키마"""
    username: str
    password: str

class AdminUserRead(UserRead): pass
class AdminUserCreate(BaseModel):
    """관리자용 사용자 생성 스키마"""
    username: str
    password: Optional[str] = None
    roles: List[str]
class AdminUserUpdate(BaseModel):
    """관리자용 사용자 정보 수정 스키마"""
    roles: Optional[List[str]] = None
    is_active: Optional[bool] = None
