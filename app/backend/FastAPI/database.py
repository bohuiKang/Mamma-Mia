import os
from sqlmodel import create_engine, SQLModel, Session, select
from dotenv import load_dotenv
from security import get_password_hash

load_dotenv()

# MySQL Database connection configuration
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "ssafy")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "mamma-mia")

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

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
