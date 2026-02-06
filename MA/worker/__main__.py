"""python -m <package>.worker 실행 진입점"""
import asyncio
from .runner import start_worker

if __name__ == "__main__":
    asyncio.run(start_worker())
