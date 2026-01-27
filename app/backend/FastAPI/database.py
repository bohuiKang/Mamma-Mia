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

DATABASE_URL = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}"

engine = create_engine(DATABASE_URL, echo=True)

def get_session():
    with Session(engine) as session:
        yield session

def init_db():
    from models import User, AuditLog, SearchSession  # Import to register models with SQLModel
    from security import get_password_hash
    from sqlmodel import select

    SQLModel.metadata.create_all(engine)

    # Initial User Creation
    with Session(engine) as session:
        # Check if admin exists
        user = session.exec(select(User).where(User.username == "admin")).first()
        if not user:
            admin_user = User(
                username="admin",
                password_hash=get_password_hash("admin123"), # Default password
                roles="admin",
                is_active=True
            )
            session.add(admin_user)
            print("Created default admin user.")
        
        # Check if operator exists
        user = session.exec(select(User).where(User.username == "operator")).first()
        if not user:
            operator_user = User(
                username="operator",
                password_hash=get_password_hash("operator123"), # Default password
                roles="operator",
                is_active=True
            )
            session.add(operator_user)
            print("Created default operator user.")
            
        session.commit()
