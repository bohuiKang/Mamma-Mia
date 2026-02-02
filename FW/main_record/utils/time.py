from __future__ import annotations
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    KST = ZoneInfo("Asia/Seoul")
except Exception:
    KST = timezone(timedelta(hours=9))

# 사람에게 보여주는 표시용 시간 KST
def now_kst() -> datetime:
    return datetime.now(tz=KST)

# DB 저장용은 UTC로 - 기기마다 설정 오류로 KST, UTC 혼재 가능성 있기 떄문에
def now_utc() -> datetime:
    return datetime.now(tz=timezone.utc)


def iso_kst(dt: datetime) -> str:
    # 사람이 보기 좋게 변환 2026-01-28T21:31:10+09:00 식으로 
    return dt.astimezone(KST).isoformat(timespec="seconds")

# dt.timestamp는 초 단위 반환이라서 밀리초 정수로 
def epoch_ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)

# 입력값 2가지라도 통일해서 넣어주는 함수
def parse_time_any(s: str) -> int:
    """Convert user input time to epoch-ms (UTC-based).

    Supports:
      - Epoch ms integer string: '1737837600000'
      - ISO-8601 string: '2026-01-28T03:00:00+09:00'
    """
    s = s.strip()
    if s.isdigit():
        n = int(s)
        # 10자리 입력 방어 로직 밀리초로 입력해야 하는데 초로 입력한 경우
        if len(s) == 10:
            return n * 1000
        return n
    dt = datetime.fromisoformat(s)
    return epoch_ms(dt)
