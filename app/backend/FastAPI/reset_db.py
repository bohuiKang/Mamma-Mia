import os
from sqlmodel import SQLModel, create_engine
from database import engine

# Ensure all models are imported so SQLModel knows about them
from models import User, CCTV, AuditLog, SearchSession, Candidate, CandidateImage, CandidateClip, RealtimeCandidate

def reset_database():
    print("WARNING: This will delete ALL data in the database.")
    # In a real environment, you'd want a confirmation prompt here, 
    # but for this automated task, we'll proceed.
    
    print("Dropping all tables...")
    SQLModel.metadata.drop_all(engine)
    
    print("Recreating all tables...")
    SQLModel.metadata.create_all(engine)
    
    print("Initializing default data...")
    from database import init_db
    init_db()
    
    print("Database has been reset successfully.")

if __name__ == "__main__":
    reset_database()
