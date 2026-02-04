import os
import time
from pathlib import Path
from datetime import datetime, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler

# This script assumes it's run from the project root.
# It uses environment variables for configuration.
STORAGE_BASE_PATH = Path(os.getenv("MAMIA_STORAGE_PATH", Path(__file__).resolve().parents[2] / "storage"))
FILE_TTL_HOURS = int(os.getenv("FILE_TTL_HOURS", 24))

def delete_old_files():
    """
    Scans the storage directory and deletes files older than FILE_TTL_HOURS.
    """
    print(f"[{datetime.now()}] Running cleanup job: Deleting files older than {FILE_TTL_HOURS} hours from {STORAGE_BASE_PATH}")
    ttl_delta = timedelta(hours=FILE_TTL_HOURS)
    now = datetime.now()
    
    if not STORAGE_BASE_PATH.exists():
        print(f"   ⚠️ Storage path {STORAGE_BASE_PATH} does not exist. Skipping.")
        return

    deleted_count = 0
    try:
        for file_path in STORAGE_BASE_PATH.rglob('*'):
            if file_path.is_file():
                try:
                    file_mod_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                    if now - file_mod_time > ttl_delta:
                        os.remove(file_path)
                        deleted_count += 1
                        # print(f"   🗑️ Deleted old file: {file_path}") # This can be very verbose
                except OSError as e:
                    print(f"   ❌ Error deleting file {file_path}: {e}")
    except Exception as e:
        print(f"   ❌ An error occurred during file scan: {e}")

    print(f"   ✅ Cleanup job finished. Deleted {deleted_count} files.")


if __name__ == "__main__":
    scheduler = BlockingScheduler(timezone="Asia/Seoul")
    # Run the job every hour
    scheduler.add_job(delete_old_files, 'interval', hours=1, misfire_grace_time=600)
    
    print("🚀 Starting cleanup scheduler...")
    print(f"   - Storage path: {STORAGE_BASE_PATH}")
    print(f"   - File TTL: {FILE_TTL_HOURS} hours")
    print("   - Job will run every hour.")
    print("Press Ctrl+C to exit")

    try:
        # Run once at startup
        delete_old_files()
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("🛑 Scheduler stopped.")
        pass
