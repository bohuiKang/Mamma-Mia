from database import engine
from sqlalchemy import text
import sqlalchemy as sa

def fix():
    tables = ["search_sessions", "candidates", "realtime_candidates"]
    with engine.connect() as conn:
        # 1. CCTV 테이블 컬럼 확인 및 통합
        try:
            # label 컬럼 추가
            conn.execute(text("ALTER TABLE cctvs ADD COLUMN IF NOT EXISTS label VARCHAR;"))
            
            # cctv_url 컬럼 추가 (기존 edge_url 대체용)
            conn.execute(text("ALTER TABLE cctvs ADD COLUMN IF NOT EXISTS cctv_url VARCHAR;"))
            
            # [마이그레이션] 만약 edge_url 컬럼의 데이터가 있다면 cctv_url로 복사
            # (컬러 존재 여부를 별도로 체크하지 않고 에러 시 무시하는 방식)
            try:
                conn.execute(text("UPDATE cctvs SET cctv_url = edge_url WHERE cctv_url IS NULL AND edge_url IS NOT NULL;"))
                print("Migrated data from edge_url to cctv_url")
            except Exception as e:
                print(f"Migration skip: {e}")
                
            print("Checked/Added label and cctv_url columns to cctvs")
        except Exception as e:
            print(f"Error updating cctvs: {e}")

        # 2. 메타데이터 컬럼 확인
        for table in tables:
            try:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS metadata JSONB;"))
                print(f"Checked/Added metadata column to {table}")
            except Exception as e:
                print(f"Error updating {table}: {e}")
        conn.commit()

if __name__ == "__main__":
    fix()
