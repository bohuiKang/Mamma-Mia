from database import engine
from sqlalchemy import text
import sqlalchemy as sa

def fix():
    tables = ["search_sessions", "candidates", "realtime_candidates"]
    with engine.connect() as conn:
        for table in tables:
            try:
                # PostgreSQL용 ALTER TABLE ... ADD COLUMN IF NOT EXISTS
                # 이미 존재하면 무시됨
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS metadata JSONB;"))
                print(f"Checked/Added metadata column to {table}")
            except Exception as e:
                print(f"Error updating {table}: {e}")
        conn.commit()

if __name__ == "__main__":
    fix()
