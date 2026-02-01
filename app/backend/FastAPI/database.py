import os
from sqlmodel import create_engine, SQLModel, Session, select
from dotenv import load_dotenv
from sqlmodel import SQLModel, create_engine, Session
from security import get_password_hash

load_dotenv()

# Build DATABASE_URL from individual components
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "ssafy")
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
MYSQL_DB = os.getenv("MYSQL_DB", "mamma-mia") 

# Ensure all models are imported so SQLModel knows about them
from models import User, CCTV, AuditLog, SearchSession, Candidate, CandidateImage, CandidateClip, RealtimeCandidate

DATABASE_URL = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}?charset=utf8mb4"

engine = create_engine(DATABASE_URL, echo=True)

def init_db():
    from models import User
    # Ensure tables exist
    SQLModel.metadata.create_all(engine)
    
    # Seeding: Add admin user if it does not exist
    with Session(engine) as session:
        try:
            # Check if admin already exists
            statement = select(User).where(User.username == "admin")
            admin_user = session.exec(statement).first()
            
            if not admin_user:
                print("Admin account not found. Initializing default admin...")
                new_admin = User(
                    username="admin",
                    password_hash=get_password_hash("admin123"),
                    roles="admin,operator",
                    is_active=True
                )
                session.add(new_admin)
                session.commit()
                print("Default admin user ('admin' / 'admin123') has been created.")
            else:
                print("Admin account already exists. Skipping initialization.")
        except Exception as e:
            print(f"Error during database initialization: {e}")
            session.rollback()

def get_session():
    with Session(engine) as session:
        yield session
