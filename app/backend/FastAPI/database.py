import os
from dotenv import load_dotenv
from sqlmodel import SQLModel, create_engine, Session

load_dotenv()

# Build DATABASE_URL from individual components
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
MYSQL_DB = os.getenv("MYSQL_DB", "mia_search_db")

from security import get_password_hash
from models import User, CCTV, AuditLog, SearchSession, Candidate, Media, Favorite # Ensure all models are registered

DATABASE_URL = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}?charset=utf8mb4"

engine = create_engine(DATABASE_URL, echo=True)

def get_session():
    with Session(engine) as session:
        yield session

def init_db():
    # Ensure all tables exist in the DB
    SQLModel.metadata.create_all(engine)
    
    # Seed initial admin user if not exists
    with Session(engine) as session:
        from sqlmodel import select
        admin_exists = session.exec(select(User).where(User.username == "admin")).first()
        if not admin_exists:
            print("--- Initializing Admin User (ID: admin / PW: admin123) ---")
            admin_user = User(
                username="admin",
                password_hash=get_password_hash("admin123"),
                roles="admin",
                is_active=True
            )
            session.add(admin_user)
            session.commit()
            print("--- Admin User Created Successfully ---")
