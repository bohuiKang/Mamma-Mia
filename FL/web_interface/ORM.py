import os
from datetime import datetime
from urllib.parse import quote_plus
from dotenv import load_dotenv

from sqlalchemy import create_engine, String, DateTime
from sqlalchemy.dialects.mysql import LONGBLOB
# 변경된 부분: orm에서 직접 DeclarativeBase를 상속받는 방식 권장
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

load_dotenv()

# DB 연결 정보 구성
MYSQL_ID = quote_plus(os.getenv('MYSQL_ID', 'root'))
MYSQL_PASSWORD = quote_plus(os.getenv('MYSQL_PASSWORD', ''))
MYSQL_HOST = quote_plus(os.getenv('MYSQL_HOST', 'localhost'))
MYSQL_PORT = quote_plus(os.getenv('MYSQL_PORT', '3306'))
MYSQL_DB = quote_plus(os.getenv('MYSQL_DB', 'fed_db'))

SQLALCHEMY_DATABASE_URL = f"mysql+pymysql://{MYSQL_ID}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}"

engine = create_engine(SQLALCHEMY_DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 2.0 방식: 클래스 형태로 Base 정의
class Base(DeclarativeBase):
    pass

# 테이블 모델 정의 (Mapped와 mapped_column 사용)
class ModelStorage(Base):
    __tablename__ = "model_storage"
    
    # 2.0 스타일은 타입을 더 명확하게 명시합니다.
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    model_binary: Mapped[bytes] = mapped_column(LONGBLOB)

class GradientPool(Base):
    __tablename__ = "gradient_pool"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    base_version: Mapped[str] = mapped_column(String(20))
    base_created_at: Mapped[datetime] = mapped_column(DateTime)
    n_samples: Mapped[int] = mapped_column()
    grad_binary: Mapped[bytes] = mapped_column(LONGBLOB)

def init_db():
    Base.metadata.create_all(bind=engine)