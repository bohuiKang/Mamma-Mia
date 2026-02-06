from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event, Index
from sqlalchemy.engine import Engine
from datetime import datetime
import json

db = SQLAlchemy()

# 1. 태스크 관리 모델
class Task(db.Model):
    __tablename__ = 'tasks'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_type = db.Column(db.String(50), nullable=False)
    payload = db.Column(db.Text, nullable=True) 
    headers = db.Column(db.Text, nullable=True, default=None)
    status = db.Column(db.String(20), default='PENDING') 
    created_at = db.Column(db.DateTime, default=datetime.now)

    def get_payload_dict(self):
        return json.loads(self.payload) if self.payload else {}

# 2. 영상 세그먼트 관리 모델 (최신 스키마 반영)
class Segment(db.Model):
    __tablename__ = 'segments'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    cctv_id = db.Column(db.String(50), nullable=False)
    session = db.Column(db.String(100), nullable=False)

    fragment_id = db.Column(db.Integer)
    source_path = db.Column(db.String(255), nullable=False, unique=True) # UNIQUE 추가

    # 시간 정보 (ms/iso)
    segment_start_ts_ms = db.Column(db.BigInteger, nullable=False) # INTEGER NOT NULL
    segment_end_ts_ms = db.Column(db.BigInteger)
    start_iso = db.Column(db.String(30), nullable=False)   # TEXT NOT NULL
    end_iso = db.Column(db.String(30))

    # PTS 및 지속 시간
    start_pts_ns = db.Column(db.BigInteger)
    end_pts_ns = db.Column(db.BigInteger)
    duration_ms = db.Column(db.Integer)

    # 비디오 메타데이터
    file_size_bytes = db.Column(db.BigInteger)
    mode = db.Column(db.String(20))
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    source_native_fps = db.Column(db.Integer)
    bitrate_kbps = db.Column(db.Integer)

    # 비디오 설명 json 데이터
    meta_json_path = db.Column(db.Text, nullable=True, default=None)

    # 삭제 정보
    deleted_at_ms = db.Column(db.BigInteger)
    delete_reason = db.Column(db.String(50))

    notes = db.Column(db.Text)

    # 인덱스 설정 (주신 스키마의 인덱스 로직 그대로 반영)
    __table_args__ = (
        Index('idx_segments_cam_time', 'cctv_id', 'segment_start_ts_ms', 'segment_end_ts_ms'),
        Index('idx_segments_time', 'segment_start_ts_ms', 'segment_end_ts_ms'),
        Index('idx_segments_deleted', 'deleted_at_ms'),
    )

def init_edge_db(app):
    """DB 초기화 및 엔진 레벨 WAL 모드 활성화"""
    db.init_app(app)

    # 모든 커넥션에 대해 WAL 모드 강제 적용
    @event.listens_for(Engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
        except Exception:
            pass
        finally:
            cursor.close()

    with app.app_context():
        db.create_all()