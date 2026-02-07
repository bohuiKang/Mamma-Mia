"""
Story 1-2 Success Criteria (Single Source of Truth)

- 문서(docs/success_criteria.md)와 동일한 값만 유지한다.
- 코드에서 매직넘버(0.30, 1.0, 5.0 등)를 직접 쓰지 말고 반드시 여기서 import한다.
- 여기 아닐 수 있음 hw_ai/config 확인
"""

# Track-level match score aggregation
MATCH_TOPK: int = 5
MATCH_THRESHOLD: float = 0.20

# Event temporal conditions (seconds)
MATCH_MIN_DURATION_SEC: float = 0.0
EVENT_COOLDOWN_SEC: float = 5.0

# Realtime preview response (B안: enter + current frame)
REALTIME_RETURN_ENTER_FRAME: bool = True
REALTIME_RETURN_CURRENT_FRAME: bool = True
