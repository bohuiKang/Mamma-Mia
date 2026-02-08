import os
from sqlmodel import create_engine, SQLModel, Session, select
from dotenv import load_dotenv
from sqlalchemy import text
from security import get_password_hash
# .env 파일로부터 환경 변수 로드
load_dotenv()

# 환경 변수로부터 PostgreSQL 연결 정보 획득
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "ssafy")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "mamma_mia") 

# SQLModel이 테이블 메타데이터를 인식하도록 모델 클래스 임포트
from models import User, CCTV, AuditLog, SearchSession, Candidate, CandidateImage, CandidateClip, RealtimeCandidate

# DB 연결 URL 조립 (psycopg2 드라이버 사용)
DATABASE_URL = f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"

# SQLAlchemy 엔진 생성 (echo=True 시 실행되는 모든 SQL문이 콘솔에 출력됨)
engine = create_engine(DATABASE_URL, echo=True)
def init_db():
    """
    데이터베이스 초기화 함수:
    1. 정의된 모든 모델을 바탕으로 테이블을 생성합니다.
    2. 기본 관리자 계정(admin/admin123)이 없는 경우 생성합니다.
    """
    from models import User
    # [추가] 벡엔드에서 유사도 검사를 위한 pgvector 확장 프로그램 설치 
    # 테이블 생성(create_all) 전에 익스텐션이 설치되어 있어야 VECTOR 타입을 인식할 수 있습니다.
    # [피드백 반영] 운영 환경 권한 이슈를 고려하여 에러 발생 시 로그만 출력하고 중단되지 않도록 예외 처리
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
    except Exception as e:
        print(f"[DB Init] Warning: 'vector' extension could not be created. {e}")
        print("[DB Init] It might already exist or the user has limited permissions.")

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
