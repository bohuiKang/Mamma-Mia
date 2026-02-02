import os
from sqlmodel import create_engine, SQLModel, Session, select
from dotenv import load_dotenv
from security import get_password_hash

# .env 파일로부터 환경 변수 로드
load_dotenv()

# 환경 변수로부터 MySQL 연결 정보 획득
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "ssafy")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
MYSQL_DB = os.getenv("MYSQL_DB", "mamma-mia") 

# SQLModel이 테이블 메타데이터를 인식하도록 모델 클래스 임포트
from models import User, CCTV, AuditLog, SearchSession, Candidate, CandidateImage, CandidateClip, RealtimeCandidate

# DB 연결 URL 조립 (pymysql 드라이버 사용 및 utf8mb4 설정)
DATABASE_URL = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}?charset=utf8mb4"

# SQLAlchemy 엔진 생성 (echo=True 시 실행되는 모든 SQL문이 콘솔에 출력됨)
engine = create_engine(DATABASE_URL, echo=True)

def init_db():
    """
    데이터베이스 초기화 함수:
    1. 정의된 모든 모델을 바탕으로 테이블을 생성합니다.
    2. 기본 관리자 계정(admin/admin123)이 없는 경우 생성합니다.
    """
    from models import User
    # 모든 테이블 생성
    SQLModel.metadata.create_all(engine)
    
    # 관리자 계정 시딩(Seeding)
    with Session(engine) as session:
        try:
            # admin 계정 유무 확인
            statement = select(User).where(User.username == "admin")
            admin_user = session.exec(statement).first()
            
            if not admin_user:
                print("관리자 계정을 찾을 수 없습니다. 기본 계정 생성을 시작합니다...")
                new_admin = User(
                    username="admin",
                    password_hash=get_password_hash("admin123"),
                    roles="admin,operator",
                    is_active=True
                )
                session.add(new_admin)
                session.commit()
                print("기본 관리자 계정('admin' / 'admin123')이 성공적으로 생성되었습니다.")
            else:
                print("관리자 계정이 이미 존재합니다. 초기화를 건너뜁니다.")
        except Exception as e:
            print(f"데이터베이스 초기화 중 에러 발생: {e}")
            session.rollback()

def get_session():
    """
    FastAPI의 의존성 주입(Dependency Injection)을 위한 세션 생성기 함수
    컨텍스트 매니저를 사용하여 작업 완료 후 자동으로 세션을 닫습니다.
    """
    with Session(engine) as session:
        yield session
