from __future__ import annotations
import os
from datetime import timedelta

from config import Config
from db.repo import SegmentRepo
from utils.time import now_utc, epoch_ms
from utils.disk import disk_free_stats

def enforce_retention(cfg: Config, repo: SegmentRepo) -> bool:
    # 지금 UTC - 정의한 보관 기간 (이것보다 길면 삭제해야하므로)
    cutoff_ms = epoch_ms(now_utc() - timedelta(days=cfg.retention_days))
    deleted = 0
    for path, st_ms in repo.list_undeleted_oldest():
        if st_ms >= cutoff_ms: # 오래된거 없어서 break
            break
        if os.path.exists(path):
            try:
                os.remove(path)
                repo.mark_deleted(path, "retention")
                deleted += 1
            except Exception:
                continue
        else:
            repo.mark_deleted(path, "missing")
            deleted += 1
    return True # GLib 타이머 콜백이 반복되게 하려는 목적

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
            break

        for path in candidates:
            if os.path.exists(path):
                try:
                    os.remove(path)
                    repo.mark_deleted(path, "low_disk")
                    deleted += 1
                except Exception:
                    continue
            else:
                repo.mark_deleted(path, "missing")
                deleted += 1

            stats = disk_free_stats(cfg.root_dir)
            if stats.free_percent >= cfg.min_free_percent and stats.free_gb >= cfg.min_free_gb:
                break

        if deleted > 2000: # 삭제가 2000개 넘으면 보호 차원에서 break
            break
    return True
