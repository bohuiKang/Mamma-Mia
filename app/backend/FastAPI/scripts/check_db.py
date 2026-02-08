import os
os.environ["SQLALCHEMY_SILENCE_UBER_WARNING"] = "1"
from database import engine
from sqlalchemy import text

# Disable logging
import logging
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

def check():
    with engine.connect() as conn:
        print("--- USERS ---")
        r = conn.execute(text("SELECT username, is_active FROM users;")).fetchall()
        for row in r:
            print(f"User: {row[0]}, Active: {row[1]}")
        
        print("--- SESSIONS ---")
        r2 = conn.execute(text("SELECT count(*) FROM search_sessions;")).fetchone()
        print(f"Search sessions count: {r2[0]}")

if __name__ == "__main__":
    check()
