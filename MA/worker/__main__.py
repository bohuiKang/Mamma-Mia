"""python -m <package>.worker 실행 진입점"""
print("--- Worker __main__.py starting... ---")
import asyncio
from .runner import start_worker
from MA.logging_setup import setup_logging

if __name__ == "__main__":
    setup_logging()
    asyncio.run(start_worker())
