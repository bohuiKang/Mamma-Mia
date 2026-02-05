from __future__ import annotations
import os
from datetime import timedelta

from fw_config import Config
from fw_db.repo import SegmentRepo
from fw_utils.fw_time import now_utc, epoch_ms
from fw_utils.fw_disk import disk_free_stats
from fw_utils.fw_log import get_logger

log = get_logger("cctv.maintenance")

def enforce_retention(cfg: Config, repo: SegmentRepo) -> bool:
    cutoff_ms = epoch_ms(now_utc() - timedelta(days=cfg.retention_days))
    deleted = 0
    while True:
        candidates = repo.oldest_deletable(limit=200)
        if not candidates:
            break
        progressed = False
        for path in candidates:
            st_ms = repo.get_start_ts(path)
            if st_ms is None:
                log.warning("retention skip: start_ts missing for %s", path)
                continue
            if st_ms >= cutoff_ms:
                if deleted:
                    log.info("retention: deleted=%d cutoff_ms=%d", deleted, cutoff_ms)
                return True
            if os.path.exists(path):
                try:
                    os.remove(path)
                    repo.mark_deleted(path, "retention")
                    deleted += 1
                    progressed = True
                except Exception as e:
                    log.warning("retention remove failed: %s (%s)", path, e)
            else:
                repo.mark_deleted(path, "missing")
                deleted += 1
                progressed = True
        if not progressed:
            log.warning("retention: no progress; stop (deleted=%d)", deleted)
            break
    if deleted:
        log.info("retention: deleted=%d cutoff_ms=%d", deleted, cutoff_ms)
    return True

def enforce_disk_safety(cfg: Config, repo: SegmentRepo) -> bool:
    stats = disk_free_stats(cfg.root_dir)
    if stats.free_percent >= cfg.min_free_percent and stats.free_gb >= cfg.min_free_gb:
        return True
    deleted = 0
    while True:
        stats = disk_free_stats(cfg.root_dir)
        if stats.free_percent >= cfg.min_free_percent and stats.free_gb >= cfg.min_free_gb:
            break
        candidates = repo.oldest_deletable(limit=20)
        if not candidates:
            log.warning("disk safety: no deletable segments left (deleted=%d)", deleted)
            break
        for path in candidates:
            if os.path.exists(path):
                try:
                    os.remove(path)
                    repo.mark_deleted(path, "low_disk")
                    deleted += 1
                except Exception as e:
                    log.warning("disk remove failed: %s (%s)", path, e)
                    continue
            else:
                repo.mark_deleted(path, "missing")
                deleted += 1
            stats = disk_free_stats(cfg.root_dir)
            if stats.free_percent >= cfg.min_free_percent and stats.free_gb >= cfg.min_free_gb:
                break
        if deleted > 2000:
            break
    return True
