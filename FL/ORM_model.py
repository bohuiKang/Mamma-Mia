import os
import json
from datetime import datetime
from typing import Optional
from urllib.parse import quote_plus
from dotenv import load_dotenv

# SQLModel 구성 요소 임포트
from sqlmodel import Field, SQLModel, create_engine, Session, select, Column, LargeBinary
from sqlalchemy.dialects.mysql import LONGBLOB

load_dotenv()

# 1. DB 연결 정보 구성 (기존과 동일)
MYSQL_ID = quote_plus(os.getenv('MYSQL_ID', 'root'))
MYSQL_PASSWORD = quote_plus(os.getenv('MYSQL_PASSWORD', 'aiotb101'))
MYSQL_HOST = quote_plus(os.getenv('MYSQL_HOST', 'localhost'))
MYSQL_PORT = quote_plus(os.getenv('MYSQL_PORT', '3306'))
MYSQL_DB = quote_plus(os.getenv('MYSQL_DB', 'fed_db'))

SQLALCHEMY_DATABASE_URL = f"mysql+pymysql://{MYSQL_ID}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}"

# SQLModel은 내부적으로 SQLAlchemy engine을 사용합니다.
engine = create_engine(SQLALCHEMY_DATABASE_URL, echo=False)

# 2. SQLModel 정의 (Pydantic + SQLAlchemy의 결합)
class ModelStorage(SQLModel, table=True):
    __tablename__ = "model_storage"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    version: str = Field(max_length=20)
    created_at: datetime = Field(default_factory=datetime.now)
    # SQLModel에서 LONGBLOB을 처리하기 위해 sa_column 사용
    model_binary: bytes = Field(sa_column=Column(LONGBLOB))

class GradientPool(SQLModel, table=True):
    __tablename__ = "gradient_pool"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    base_version: str = Field(max_length=20)
    base_created_at: datetime
    n_samples: int
    grad_binary: bytes = Field(sa_column=Column(LONGBLOB))

# 3. DB 초기화 함수
def init_db():
    SQLModel.metadata.create_all(engine)

# 4. 세션 생성 함수 (FastAPI 의존성 주입용 또는 직접 사용용)
def get_session():
    with Session(engine) as session:
        yield session