import logging
import sys
# Disable all logging
logging.disable(logging.CRITICAL)

from database import engine
from sqlalchemy import text
try:
    with engine.connect() as conn:
        res = conn.execute(text("SELECT * FROM cctvs LIMIT 0"))
        cols = list(res.keys())
        print(f"RESULT_CCTV_COLS: {cols}")
except Exception as e:
    print(f"RESULT_ERR: {e}")
