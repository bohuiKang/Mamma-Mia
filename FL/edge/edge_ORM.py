from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json

db = SQLAlchemy()

class Task(db.Model):
    __tablename__ = 'tasks'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_type = db.Column(db.String(50), nullable=False) # 'SEARCH', 'TRAIN', 'RELOAD'
    # JSON 데이터를 통째로 저장할 컬럼
    payload = db.Column(db.Text, nullable=True) 
    status = db.Column(db.String(20), default='PENDING') # PENDING, PROCESSING, COMPLETED
    created_at = db.Column(db.DateTime, default=datetime.now)

    def get_payload_dict(self):
        """저장된 JSON 문자열을 파이썬 dict로 변환"""
        return json.loads(self.payload) if self.payload else {}
    
def init_edge_db(app):
    """DB 초기화 및 WAL 모드 활성화"""
    db.init_app(app)
    with app.app_context():
        db.create_all()
        # 중요: SQLite WAL 모드 설정 (멀티 프로세스 환경 필수)
        db.session.execute(db.text("PRAGMA journal_mode=WAL;"))