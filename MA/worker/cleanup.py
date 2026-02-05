import os
import time
from pathlib import Path
from datetime import datetime, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler
from .redis_client import rd

# This script assumes it's run from the project root.
# It uses environment variables for configuration.
STORAGE_BASE_PATH = Path(os.getenv("MAMIA_STORAGE_PATH", Path(__file__).resolve().parents[2] / "storage"))
FILE_TTL_HOURS = int(os.getenv("FILE_TTL_HOURS", 24))
PROCESSED_SET_KEY = "set:files:processed"

def delete_old_files():
    """
    [Fallback Job] Scans the entire storage directory and deletes files older than FILE_TTL_HOURS.
    This is a safety net for any files missed by the primary cleanup job.
    """
    print(f"[{datetime.now()}] Running fallback cleanup job: Deleting files older than {FILE_TTL_HOURS} hours...")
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
                except OSError as e:
                    print(f"   ❌ Error deleting old file {file_path}: {e}")
    except Exception as e:
        print(f"   ❌ An error occurred during old file scan: {e}")

    if deleted_count > 0:
        print(f"   ✅ Fallback job finished. Deleted {deleted_count} old files.")

def delete_processed_files():
    """
    [Primary Job] Deletes files that have been successfully processed by the worker.
    It reads file paths from a Redis Set.
    """
    print(f"[{datetime.now()}] Running primary cleanup job: Deleting processed files...")
    
    deleted_count = 0
    try:
        # Retrieve and remove up to 500 paths from the set in one go
        file_paths_to_delete = rd.spop(PROCESSED_SET_KEY, 500)
        
        for path_str in file_paths_to_delete:
            if not path_str:
                continue
            
            try:
                os.remove(path_str)
                deleted_count += 1
            except FileNotFoundError:
                # File might have been already deleted by the other job, which is fine.
                pass
            except OSError as e:
                print(f"   ❌ Error deleting processed file {path_str}: {e}")
                # Optional: Push back to Redis if deletion fails? For now, we just log.
    except Exception as e:
        print(f"   ❌ An error occurred while fetching processed files from Redis: {e}")
    
    if deleted_count > 0:
        print(f"   ✅ Primary job finished. Deleted {deleted_count} processed files.")


if __name__ == "__main__":
    scheduler = BlockingScheduler(timezone="Asia/Seoul")
    
    # Job 1: Delete successfully processed files frequently.
    scheduler.add_job(delete_processed_files, 'interval', minutes=5, misfire_grace_time=60)
    
    # Job 2: Delete any old files as a fallback, less frequently.
    scheduler.add_job(delete_old_files, 'interval', hours=1, misfire_grace_time=600)
    
    print("🚀 Starting cleanup scheduler with two jobs...")
    print(f"   - Primary Job (Processed Files): Runs every 5 minutes.")
    print(f"   - Fallback Job (Old Files): Runs every 1 hour.")
    print(f"   - Storage path: {STORAGE_BASE_PATH}")
    print(f"   - File TTL: {FILE_TTL_HOURS} hours")
    print("Press Ctrl+C to exit")

    try:
        # Run once at startup for immediate cleanup
        delete_processed_files()
        delete_old_files()
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("🛑 Scheduler stopped.")
        pass
