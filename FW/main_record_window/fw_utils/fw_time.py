from __future__ import annotations

from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
    KST = ZoneInfo("Asia/Seoul")
except Exception:
    KST = timezone(timedelta(hours=9))

def now_kst() -> datetime:
    return datetime.now(tz=KST)

def now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)

def iso_kst(dt: datetime) -> str:
    return dt.astimezone(KST).isoformat(timespec="seconds")

def epoch_ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)

def parse_time_any(s: str) -> int:
    s = s.strip()
    if s.isdigit():
        n = int(s)
        if len(s) == 10:
            return n * 1000
        return n
    dt = datetime.fromisoformat(s)
    return epoch_ms(dt)
