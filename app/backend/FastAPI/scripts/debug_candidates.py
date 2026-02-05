from database import engine
from sqlmodel import Session, select
from models import Candidate

with Session(engine) as session:
    statement = select(Candidate).order_by(Candidate.id.desc()).limit(10)
    results = session.exec(statement).all()
    if not results:
        print("No candidates found.")
    for c in results:
        print(f"ID: {c.id}, UID: {c.event_uid}, Session: {c.search_session_id}, CCTV_DB_ID: {c.cctv_db_id}, CCTV_ID: {c.cctv_id}")
