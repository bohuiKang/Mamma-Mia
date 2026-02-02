"""python -m <package>.worker 실행 진입점"""

from worker.runner import start_worker

if __name__ == "__main__":
    start_worker()
