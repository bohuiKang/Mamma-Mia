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
    """
    TTL(retention_days) 지난 세그먼트를 삭제한다.
    정책: '닫힌 세그먼트(segment_end_ts_ms NOT NULL)'만 삭제 대상.
    """

    # 지금 UTC - 정의한 보관 기간 (이것보다 길면 삭제해야하므로)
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

            # 오래된 순으로 오기 때문에 cutoff에 도달하면 여기서 종료 가능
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
            log.warning("disk safety: no deletable segments left (deleted=%d)", deleted)  # ✅ optional
            break

        for path in candidates:
            if os.path.exists(path):
                try:
                    os.remove(path)
                    repo.mark_deleted(path, "low_disk")
                    deleted += 1
                except Exception as e:
                    log.warning("disk remove failed: %s (%s)", path, e)  # ✅ 핵심 수정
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
