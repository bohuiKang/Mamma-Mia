from datetime import datetime, timedelta, timezone
from typing import Optional, List, Any
from sqlmodel import SQLModel, Field, Relationship, Column
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

# --- 유틸리티 및 헬퍼 함수 ---
def get_current_time():
    """현재 한국 시각(KST, UTC+9)을 반환하는 함수"""
    return datetime.now(timezone(timedelta(hours=9)))

# --- 사용자 관련 모델 ---
class User(SQLModel, table=True):
    """시스템 사용자 계정 테이블 클래스"""
    __tablename__ = "users"
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True) # 중복 불가 아이디
    password_hash: str # 해시화된 비밀번호
    roles: Optional[str] = Field(default="operator") # 권한 (콤마로 구분, e.g. "admin,operator")
    is_active: bool = Field(default=True) # 계정 활성화 상태
    created_at: datetime = Field(default_factory=get_current_time) # 계정 생성일

    # 관계 설정
    sessions: List["SearchSession"] = Relationship(back_populates="user")
    audit_logs: List["AuditLog"] = Relationship(back_populates="user")

# --- 탐색 세션 관련 모델 ---
class SearchSession(SQLModel, table=True):
    """사용자가 요청한 탐색 작업(세션) 정보를 저장하는 테이블 클래스"""
    __tablename__ = "search_sessions"
    id: Optional[int] = Field(default=None, primary_key=True)
    search_id: str = Field(unique=True, index=True) # 외부 식별자 (UUID 등)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id") # 요청한 사용자 ID
    raw_text: Optional[str] = Field(default=None, sa_column=Column(sa.Text)) # 사용자의 자연어 입력 질의
    cctvs: Optional[Any] = Field(default=None, sa_column=Column(sa.JSON)) # 탐색 대상 CCTV ID 목록
    search_start_time: Optional[datetime] = Field(default=None) # 탐색 범위 시작 시각
    search_end_time: Optional[datetime] = Field(default=None) # 탐색 범위 종료 시각
    request_time: Optional[datetime] = Field(default=None) # 실제 요청 시각
    status: Optional[str] = Field(default="created") # [추가] 세션 상태 (created, processing, completed 등)
    ingest_token_id: Optional[int] = Field(default=None) # [추가] ingest 토큰 참조 보관용
    completed_cctvs: Optional[Any] = Field(default=None, sa_column=Column(sa.JSON)) # [추가] 탐색 완료된 CCTV 목록 (JSON)
    auth_token_hash: Optional[str] = Field(default=None, index=True) # Edge/Main AI 인증용 키 (해시 저장)
    token_expires_at: Optional[datetime] = Field(default=None) # 토큰 만료 시간 (권장: 1시간)
    created_at: datetime = Field(default_factory=get_current_time) # 기록 생성 시각
    extra_metadata: Optional[Any] = Field(default=None, sa_column=Column("metadata", sa.JSON)) # [추가]

    # 관계 설정
    user: Optional[User] = Relationship(back_populates="sessions")
    candidates: List["Candidate"] = Relationship(back_populates="search_session")
    realtime_candidates: List["RealtimeCandidate"] = Relationship(back_populates="search_session")

# --- CCTV 관련 모델 ---
class CCTV(SQLModel, table=True):
    """CCTV 단말장치 정보를 관리하는 테이블 클래스"""
    __tablename__ = "cctvs"
    id: Optional[int] = Field(default=None, primary_key=True)
    cctv_id: str = Field(unique=True, index=True) # 장비 고유 비즈니스 ID (e.g. CAM01)
    label: Optional[str] = Field(default=None) # 사용자 표시 이름
    location: Optional[str] = Field(default=None) # 설치 위치 설명
    x_pos: Optional[float] = Field(default=0.0) # 지도 위의 X 좌표 (%)
    y_pos: Optional[float] = Field(default=0.0) # 지도 위의 Y 좌표 (%)
    is_active: bool = Field(default=True) # 운영 여부
    cctv_url: Optional[str] = Field(default=None) # Edge 장치 제어용 엔드포인트 URL
    created_at: datetime = Field(default_factory=get_current_time) # 등록 일시

# --- 감사 로그 관련 모델 ---
class AuditLog(SQLModel, table=True):
    """시스템 활동 및 작업 이력을 기록하는 테이블 클래스"""
    __tablename__ = "audit_logs"
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="users.id") # 작업한 사용자
    user_name: Optional[str] = Field(default=None) # 기록 당시의 사용자명 (탈퇴 대비)
    action_type: str # 작업 유형 (CREATE, LOGIN, SEARCH_START 등)
    resource: str # 대상 리소스 (CCTV, USER, SEARCH 등)
    resource_id: Optional[str] = Field(default=None) # 대상 리소스의 식별자
    details: Optional[str] = Field(default=None, sa_column=Column(sa.Text)) # 작업 상세 내용
    created_at: datetime = Field(default_factory=get_current_time) # 로그 발생 일시

    user: Optional[User] = Relationship(back_populates="audit_logs")

# --- 후보군(객체 발견) 관련 모델 ---
class Candidate(SQLModel, table=True):
    """과거 기간 탐색에서 발견된 후보 객체 메타 데이터 클래스"""
    __tablename__ = "candidates"
    id: Optional[int] = Field(default=None, primary_key=True)
    event_uid: str = Field(unique=True, index=True) # AI 엔진이 부여한 이벤트 고유 ID
    search_session_id: Optional[int] = Field(default=None, foreign_key="search_sessions.id") # 소속 세션
    # [피드백 반영] 비즈니스 ID(str) 대신 정수 PK(int)를 참조하도록 변경하여 매퍼 안정성 확보
    cctv_db_id: Optional[int] = Field(default=None, foreign_key="cctvs.id", index=True) 
    cctv_id: Optional[str] = Field(default=None, index=True) # 비즈니스 ID (e.g. CAM01) - 스키마 정합성 유지
    siglip_score: Optional[float] = Field(default=None) # AI 분석 유사도 점수
    edge_score: Optional[float] = Field(default=None) # [추가] 엣지에서 계산한 점수
    embedding: Optional[Any] = Field(default=None, sa_column=Column(Vector(512))) # pgvector 컬럼
    extra_metadata: Optional[Any] = Field(default=None, sa_column=Column("metadata", sa.JSON)) # [변경] metadata는 예약어이므로 이름 변경
    created_at: datetime = Field(default_factory=get_current_time) # 기록 시점 (발견 시각으로 활용)

    # 관계 설정
    search_session: Optional[SearchSession] = Relationship(back_populates="candidates")
    cctv: Optional["CCTV"] = Relationship()
    images: List["CandidateImage"] = Relationship(back_populates="candidate")
    clips: List["CandidateClip"] = Relationship(back_populates="candidate")

class CandidateImage(SQLModel, table=True):
    """후보 객체에 연결된 이미지(썸네일 등) 정보 클래스"""
    __tablename__ = "candidate_images"
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: Optional[int] = Field(default=None, foreign_key="candidates.id") # 일반 후보 연결
    realtime_candidate_id: Optional[int] = Field(default=None, foreign_key="realtime_candidates.id") # 실시간 후보 연결
    web_image_path: str # 웹에서 접근 가능한 이미지 파일 경로
    created_at: datetime = Field(default_factory=get_current_time)

    # 관계 설정
    candidate: Optional[Candidate] = Relationship(back_populates="images")
    realtime_candidate: Optional["RealtimeCandidate"] = Relationship(back_populates="images")
    thumbnail_for_clips: List["CandidateClip"] = Relationship(back_populates="thumbnail_image")

class CandidateClip(SQLModel, table=True):
    """후보 객체 발견 전후 상황을 담은 영상 클립 정보 클래스"""
    __tablename__ = "candidate_clips"
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: Optional[int] = Field(default=None, foreign_key="candidates.id")
    realtime_candidate_id: Optional[int] = Field(default=None, foreign_key="realtime_candidates.id")
    web_clip_path: str # 웹에서 접근 가능한 영상 파일 경로
    clip_start_time: Optional[datetime] = Field(default=None) # 원본 영상 기준 시작 시각
    clip_end_time: Optional[datetime] = Field(default=None) # 원본 영상 기준 종료 시각
    duration_sec: Optional[float] = Field(default=None) # 영상 길이 (초)
    thumbnail_image_id: Optional[int] = Field(default=None, foreign_key="candidate_images.id") # 클립의 썸네일 정보
    priority: int = Field(default=2) # 1: 실시간, 2: 과거
    created_at: datetime = Field(default_factory=get_current_time)

    # 관계 설정
    candidate: Optional[Candidate] = Relationship(back_populates="clips")
    realtime_candidate: Optional["RealtimeCandidate"] = Relationship(back_populates="clips")
    thumbnail_image: Optional[CandidateImage] = Relationship(back_populates="thumbnail_for_clips")

class RealtimeCandidate(SQLModel, table=True):
    """실시간 구간 탐색에서 발견된 긴급 알림 대상 후보 클래스"""
    __tablename__ = "realtime_candidates"
    id: Optional[int] = Field(default=None, primary_key=True)
    event_uid: str = Field(unique=True, index=True) # 고유 이벤트 ID
    search_session_id: Optional[int] = Field(
        default=None, 
        sa_column=sa.Column(sa.Integer, sa.ForeignKey("search_sessions.id", ondelete="CASCADE"))
    )
    # [피드백 반영] 비즈니스 ID(str) 대신 정수 PK(int)를 참조하도록 변경
    cctv_db_id: Optional[int] = Field(default=None, foreign_key="cctvs.id", index=True) 
    cctv_id: Optional[str] = Field(default=None, index=True) # 비즈니스 ID (e.g. CAM01) - 스키마 정합성 유지
    edge_score: Optional[float] = Field(default=None) # [추가] 엣지에서 계산한 점수
    extra_metadata: Optional[Any] = Field(default=None, sa_column=Column("metadata", sa.JSON)) # [변경] metadata는 예약어이므로 이름 변경
    created_at: datetime = Field(default_factory=get_current_time) # 발견 시각

    # 관계 설정
    search_session: Optional[SearchSession] = Relationship(back_populates="realtime_candidates")
    cctv: Optional["CCTV"] = Relationship() # [추가] CCTV 관계 추가
    images: List[CandidateImage] = Relationship(back_populates="realtime_candidate")
    clips: List[CandidateClip] = Relationship(back_populates="realtime_candidate")
