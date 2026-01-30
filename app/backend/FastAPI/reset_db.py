from database import engine
from sqlalchemy import text

def reset_search_data():
    with engine.connect() as conn:
        print("Cleaning up search data...")
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        conn.execute(text("TRUNCATE TABLE candidate_images;"))
        conn.execute(text("TRUNCATE TABLE candidate_clips;"))
        conn.execute(text("TRUNCATE TABLE candidates;"))
        conn.execute(text("TRUNCATE TABLE search_sessions;"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        conn.commit()
    print("Successfully wiped all search-related tables.")

if __name__ == "__main__":
    reset_search_data()
